"""Cuentas por cobrar (RF-09).

Responsabilidad: vista financiera de las ventas a crédito con saldo pendiente
de TODOS los clientes, con antigüedad de la deuda. El saldo se calcula con la
misma subconsulta que usa RF-07 (clientes_saldo.SQL_PAGADO_VENTA): no se
duplica. Los cobros se registran con el endpoint de abonos de clientes
(POST /api/clientes/<id>/pagos).
"""
from decimal import Decimal

from clientes_saldo import SQL_PAGADO_VENTA
from fechas_periodo import SQL_FECHA_LOCAL, hoy_local, zona
from serializacion_json import fila_a_dict

TRAMOS = (("0-30", 0, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("+90", 91, None))


def _tramo(dias: int) -> str:
    for nombre, minimo, maximo in TRAMOS:
        if dias >= minimo and (maximo is None or dias <= maximo):
            return nombre
    return TRAMOS[0][0]


def listar_cuentas_cobrar(cur, cliente_id: int | None = None) -> dict:
    hoy = hoy_local(cur)
    params = {"tz": zona(), "cliente": cliente_id}
    cur.execute(
        f"""SELECT * FROM (
                SELECT v.id AS venta_id, v.numero, {SQL_FECHA_LOCAL('v.fecha')} AS fecha, v.total,
                       vc.cliente_id, c.nombre AS cliente, c.telefono,
                       {SQL_PAGADO_VENTA} AS pagado,
                       v.total - {SQL_PAGADO_VENTA} AS saldo
                FROM ventas_clientes vc
                JOIN ventas v ON v.id = vc.venta_id
                JOIN clientes c ON c.id = vc.cliente_id
                WHERE vc.condicion_pago = 'credito' AND v.estado = 'activa'
                  AND (%(cliente)s::int IS NULL OR vc.cliente_id = %(cliente)s::int)
            ) t WHERE t.saldo > 0
            ORDER BY t.fecha, t.venta_id""",
        params,
    )
    filas = cur.fetchall()

    cuentas = []
    por_cliente: dict[int, dict] = {}
    por_tramo = {nombre: Decimal("0") for nombre, _, _ in TRAMOS}
    total = Decimal("0")
    for fila in filas:
        cta = fila_a_dict(fila)
        cuentas.append(cta)
        dias = (hoy - fila["fecha"]).days
        cta["dias"] = dias
        cta["tramo"] = _tramo(dias)
        saldo = Decimal(str(cta["saldo"]))
        total += saldo
        por_tramo[cta["tramo"]] += saldo
        grupo = por_cliente.setdefault(cta["cliente_id"], {
            "cliente_id": cta["cliente_id"], "cliente": cta["cliente"],
            "telefono": cta["telefono"], "ventas": 0, "saldo": Decimal("0"), "dias_max": 0})
        grupo["ventas"] += 1
        grupo["saldo"] += saldo
        grupo["dias_max"] = max(grupo["dias_max"], dias)

    return {
        "total": float(total),
        "cuentas": cuentas,
        "por_cliente": sorted(({**g, "saldo": float(g["saldo"])} for g in por_cliente.values()),
                              key=lambda g: -g["saldo"]),
        "por_antiguedad": [{"tramo": t, "saldo": float(s)} for t, s in por_tramo.items()],
    }

