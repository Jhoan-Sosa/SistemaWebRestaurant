"""Cuentas por pagar (RF-09) y pagos a proveedores.

Responsabilidad: calcular lo que se debe a proveedores por compras a CRÉDITO
y registrar sus pagos/abonos.

El saldo NO se almacena: se calcula desde compras + pagos_proveedores.
  saldo de una compra a crédito = compras.total − Σ pagos_proveedores.monto
  saldo de un proveedor         = Σ saldo de sus compras a crédito
Las compras al contado (y las antiguas sin condición) tienen saldo 0.

Concurrencia: registrar_pago_proveedor bloquea la compra (FOR UPDATE) para que
dos pagos simultáneos no superen el saldo. Si el pago es en efectivo, verifica
dentro de la misma transacción que la caja del día no esté cerrada.
"""
from decimal import Decimal

from fechas_periodo import hoy_local
from finanzas_caja_bloqueo import verificar_caja_no_cerrada
from serializacion_json import fila_a_dict, filas_a_lista

# Subconsulta reutilizable: total pagado de una compra (alias c = compras)
SQL_PAGADO_COMPRA = "(SELECT COALESCE(SUM(pp.monto), 0) FROM pagos_proveedores pp WHERE pp.compra_id = c.id)"

# Saldo por pagar de un proveedor (placeholder {proveedor}) — usable como subconsulta
SQL_SALDO_PROVEEDOR = f"""
    (SELECT COALESCE(SUM(c.total - {SQL_PAGADO_COMPRA}), 0)
     FROM recepciones_compra rc JOIN compras c ON c.id = rc.compra_id
     WHERE rc.proveedor_id = {{proveedor}} AND rc.condicion_pago = 'credito')
"""

# Saldo de una compra (alias c = compras, rc = recepciones_compra LEFT JOIN)
SQL_SALDO_COMPRA = f"(CASE WHEN rc.condicion_pago = 'credito' THEN c.total - {SQL_PAGADO_COMPRA} ELSE 0 END)"


def saldo_proveedor(cur, proveedor_id: int) -> Decimal:
    cur.execute(f"SELECT {SQL_SALDO_PROVEEDOR.format(proveedor='%s')} AS saldo", (proveedor_id,))
    return Decimal(str(cur.fetchone()["saldo"]))


def total_por_pagar(cur) -> float:
    cur.execute(f"""
        SELECT COALESCE(SUM(c.total - {SQL_PAGADO_COMPRA}), 0) AS total
        FROM recepciones_compra rc JOIN compras c ON c.id = rc.compra_id
        WHERE rc.condicion_pago = 'credito'
    """)
    return float(cur.fetchone()["total"])


def listar_cuentas_pagar(cur, proveedor_id: int | None = None) -> dict:
    hoy = hoy_local(cur)
    cur.execute(
        f"""SELECT * FROM (
                SELECT c.id AS compra_id, c.numero, c.fecha, c.total,
                       rc.proveedor_id, COALESCE(pr.razon_social, c.proveedor) AS proveedor,
                       oc.numero AS orden_numero, rc.fecha_vencimiento,
                       {SQL_PAGADO_COMPRA} AS pagado,
                       c.total - {SQL_PAGADO_COMPRA} AS saldo
                FROM recepciones_compra rc
                JOIN compras c ON c.id = rc.compra_id
                LEFT JOIN proveedores pr ON pr.id = rc.proveedor_id
                LEFT JOIN ordenes_compra oc ON oc.id = rc.orden_id
                WHERE rc.condicion_pago = 'credito'
                  AND (%(proveedor)s::int IS NULL OR rc.proveedor_id = %(proveedor)s::int)
            ) t WHERE t.saldo > 0
            ORDER BY t.fecha_vencimiento NULLS LAST, t.compra_id""",
        {"proveedor": proveedor_id},
    )
    filas = cur.fetchall()

    cuentas, total, vencido = [], Decimal("0"), Decimal("0")
    por_proveedor: dict = {}
    for fila in filas:
        cta = fila_a_dict(fila)
        venc = fila["fecha_vencimiento"]
        cta["dias_para_vencer"] = (venc - hoy).days if venc else None
        cta["vencida"] = bool(venc and venc < hoy)
        saldo = Decimal(str(fila["saldo"]))
        total += saldo
        if cta["vencida"]:
            vencido += saldo
        clave = cta["proveedor_id"] or 0
        grupo = por_proveedor.setdefault(clave, {
            "proveedor_id": cta["proveedor_id"], "proveedor": cta["proveedor"],
            "compras": 0, "saldo": Decimal("0"), "vencido": Decimal("0")})
        grupo["compras"] += 1
        grupo["saldo"] += saldo
        if cta["vencida"]:
            grupo["vencido"] += saldo
        cuentas.append(cta)

    return {
        "total": float(total),
        "vencido": float(vencido),
        "por_vencer": float(total - vencido),
        "cuentas": cuentas,
        "por_proveedor": sorted(
            ({**g, "saldo": float(g["saldo"]), "vencido": float(g["vencido"])} for g in por_proveedor.values()),
            key=lambda g: -g["saldo"]),
    }


def registrar_pago_proveedor(db, usuario_id: int, datos: dict) -> dict:
    """Paga (total o parcialmente) una compra a crédito. Hace commit."""
    cur = db.cursor()
    cur.execute(
        """SELECT c.id, c.numero, c.total, rc.condicion_pago, rc.proveedor_id
           FROM compras c LEFT JOIN recepciones_compra rc ON rc.compra_id = c.id
           WHERE c.id = %s FOR UPDATE OF c""",
        (datos["compra_id"],),
    )
    compra = cur.fetchone()
    if not compra:
        raise LookupError("Compra no encontrada.")
    if compra["condicion_pago"] != "credito":
        raise ValueError(f"La compra {compra['numero']} fue al contado: no tiene saldo por pagar.")

    cur.execute(f"SELECT {SQL_PAGADO_COMPRA} AS pagado FROM compras c WHERE c.id = %s", (compra["id"],))
    saldo = Decimal(str(compra["total"])) - Decimal(str(cur.fetchone()["pagado"]))
    monto = Decimal(str(datos["monto"]))
    if saldo <= 0:
        raise ValueError(f"La compra {compra['numero']} ya está pagada.")
    if monto > saldo:
        raise ValueError(f"El monto supera el saldo de la compra (S/ {saldo:.2f}).")

    if datos["metodo_pago"] == "efectivo":
        verificar_caja_no_cerrada(cur, hoy_local(cur))

    cur.execute(
        """INSERT INTO pagos_proveedores (compra_id, proveedor_id, monto, metodo_pago, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (compra["id"], compra["proveedor_id"], monto, datos["metodo_pago"], usuario_id,
         datos.get("notas", "")),
    )
    pago_id = cur.fetchone()["id"]
    db.commit()
    return {"ok": True, "pago_id": pago_id, "compra_id": compra["id"], "numero": compra["numero"],
            "monto": float(monto), "saldo_restante": float(saldo - monto)}


def listar_pagos_proveedores(cur, proveedor_id: int | None = None, compra_id: int | None = None,
                             limit: int = 100) -> list[dict]:
    cur.execute(
        """SELECT pp.id, pp.compra_id, c.numero AS compra_numero, pp.proveedor_id,
                  COALESCE(pr.razon_social, c.proveedor) AS proveedor,
                  pp.monto, pp.metodo_pago, pp.notas, pp.fecha, u.nombre AS usuario
           FROM pagos_proveedores pp
           JOIN compras c ON c.id = pp.compra_id
           LEFT JOIN proveedores pr ON pr.id = pp.proveedor_id
           LEFT JOIN usuarios u ON u.id = pp.usuario_id
           WHERE (%(proveedor)s::int IS NULL OR pp.proveedor_id = %(proveedor)s::int)
             AND (%(compra)s::int IS NULL OR pp.compra_id = %(compra)s::int)
           ORDER BY pp.fecha DESC, pp.id DESC LIMIT %(limit)s""",
        {"proveedor": proveedor_id, "compra": compra_id, "limit": limit},
    )
    return filas_a_lista(cur.fetchall())
