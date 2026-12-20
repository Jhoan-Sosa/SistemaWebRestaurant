"""Saldo pendiente de pago de clientes (RF-07).

Responsabilidad: calcular el saldo pendiente y registrar pagos/abonos.

El saldo NO se almacena: se calcula siempre desde ventas + pagos, así nunca
se desincroniza al crear o anular ventas.
  saldo de una venta a crédito = ventas.total − Σ pagos_clientes.monto
  saldo del cliente            = Σ saldo de sus ventas ACTIVAS a crédito
Las ventas al contado tienen saldo 0. Una venta anulada deja de sumar.

Concurrencia: registrar_abono bloquea la fila del cliente (FOR UPDATE) para
que dos abonos simultáneos no superen el saldo.
"""
from decimal import Decimal

from serializacion_json import filas_a_lista

# Subconsulta reutilizable: total pagado por venta
SQL_PAGADO_VENTA = "(SELECT COALESCE(SUM(pc.monto), 0) FROM pagos_clientes pc WHERE pc.venta_id = v.id)"

# Saldo pendiente total de un cliente (parámetro: cliente_id) — usable como subconsulta
SQL_SALDO_CLIENTE = f"""
    (SELECT COALESCE(SUM(v.total - {SQL_PAGADO_VENTA}), 0)
     FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
     WHERE vc.cliente_id = {{cliente}} AND vc.condicion_pago = 'credito' AND v.estado = 'activa')
"""


def ventas_pendientes(cur, cliente_id: int) -> list[dict]:
    """Ventas activas a crédito con saldo > 0, de la más antigua a la más reciente."""
    cur.execute(
        f"""SELECT * FROM (
                SELECT v.id AS venta_id, v.numero, v.fecha, v.total,
                       {SQL_PAGADO_VENTA} AS pagado,
                       v.total - {SQL_PAGADO_VENTA} AS saldo
                FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
                WHERE vc.cliente_id = %s AND vc.condicion_pago = 'credito'
                  AND v.estado = 'activa'
            ) t WHERE t.saldo > 0
            ORDER BY t.fecha, t.venta_id""",
        (cliente_id,),
    )
    return cur.fetchall()


def resumen_saldo(cur, cliente_id: int) -> dict:
    pendientes = ventas_pendientes(cur, cliente_id)
    saldo = sum((Decimal(p["saldo"]) for p in pendientes), Decimal("0"))
    return {
        "cliente_id": cliente_id,
        "saldo_pendiente": float(saldo),
        "ventas_pendientes": filas_a_lista(pendientes),
    }


def saldo_total_por_cobrar(cur) -> float:
    """Suma del saldo pendiente de todos los clientes (KPI 'Por cobrar')."""
    cur.execute(f"""
        SELECT COALESCE(SUM(v.total - {SQL_PAGADO_VENTA}), 0) AS total
        FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
        WHERE vc.condicion_pago = 'credito' AND v.estado = 'activa'
    """)
    return float(cur.fetchone()["total"])


def insertar_pago(cur, cliente_id: int, venta_id: int, monto, metodo_pago: str,
                  tipo: str, usuario_id: int, notas: str = "") -> int:
    """Inserta un pago dentro de la transacción del llamador (sin commit)."""
    cur.execute(
        """INSERT INTO pagos_clientes (cliente_id, venta_id, monto, metodo_pago, tipo, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (cliente_id, venta_id, monto, metodo_pago, tipo, usuario_id, notas),
    )
    return cur.fetchone()["id"]


def registrar_abono(db, usuario_id: int, cliente_id: int, datos: dict) -> dict:
    """
    Registra un abono. Con venta_id se aplica a esa venta; sin venta_id se
    reparte entre las ventas pendientes, de la más antigua a la más reciente.
    El monto no puede superar el saldo pendiente. Hace commit.
    """
    cur = db.cursor()
    cur.execute("SELECT id FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
    if not cur.fetchone():
        raise LookupError("Cliente no encontrado.")

    pendientes = ventas_pendientes(cur, cliente_id)
    if datos.get("venta_id"):
        pendientes = [p for p in pendientes if p["venta_id"] == datos["venta_id"]]
        if not pendientes:
            raise ValueError("La venta indicada no tiene saldo pendiente para este cliente.")

    saldo = sum((Decimal(p["saldo"]) for p in pendientes), Decimal("0"))
    restante = Decimal(str(datos["monto"]))
    if saldo <= 0:
        raise ValueError("El cliente no tiene saldo pendiente.")
    if restante > saldo:
        raise ValueError(f"El monto supera el saldo pendiente (S/ {saldo:.2f}).")

    aplicados = []
    for p in pendientes:
        if restante <= 0:
            break
        aplicar = min(restante, Decimal(p["saldo"]))
        pago_id = insertar_pago(cur, cliente_id, p["venta_id"], aplicar, datos["metodo_pago"],
                                "abono", usuario_id, datos.get("notas", ""))
        aplicados.append({"pago_id": pago_id, "venta_id": p["venta_id"],
                          "numero": p["numero"], "monto": float(aplicar)})
        restante -= aplicar

    db.commit()
    return {"ok": True, "aplicado": aplicados, "saldo_restante": float(saldo - Decimal(str(datos["monto"])))}


def listar_pagos(cur, cliente_id: int, limit: int = 100) -> list[dict]:
    cur.execute(
        """SELECT pc.id, pc.venta_id, v.numero AS venta_numero, v.estado AS venta_estado,
                  pc.monto, pc.metodo_pago, pc.tipo, pc.notas, pc.fecha, u.nombre AS usuario
           FROM pagos_clientes pc
           JOIN ventas v ON v.id = pc.venta_id
           LEFT JOIN usuarios u ON u.id = pc.usuario_id
           WHERE pc.cliente_id = %s
           ORDER BY pc.fecha DESC, pc.id DESC LIMIT %s""",
        (cliente_id, limit),
    )
    return filas_a_lista(cur.fetchall())
