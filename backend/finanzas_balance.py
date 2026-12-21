"""Balance del período (RF-09).

Responsabilidad: resumir la situación financiera de un período.
  - Flujo de caja (lo cobrado y lo pagado): ingresos − egresos, por origen y
    método de pago, leídos de finanzas_ingresos / finanzas_egresos.
  - Devengado (lo vendido y lo comprado, cobrado o no): ventas activas y compras.
  - Saldos actuales de cuentas por cobrar y por pagar.
  - serie_diaria: ingresos, egresos y neto por día (la usa el reporte
    "Ingresos vs egresos" de RF-10).
"""
from decimal import Decimal

from clientes_saldo import saldo_total_por_cobrar
from fechas_periodo import SQL_FECHA_LOCAL, parametros_periodo
from finanzas_cuentas_pagar import total_por_pagar
from finanzas_egresos import ORIGENES_EGRESO, SQL_FUENTES_EGRESOS
from finanzas_ingresos import ORIGENES_INGRESO, SQL_FUENTES_INGRESOS
from finanzas_movimientos import agrupar_flujo, total_de
from serializacion_json import filas_a_lista


def _con_etiqueta(grupos: list[dict], etiquetas: dict) -> list[dict]:
    return [{**g, "etiqueta": etiquetas.get(g["clave"], g["clave"])} for g in grupos]


def _devengado(cur, desde, hasta) -> dict:
    params = parametros_periodo(desde, hasta)
    cur.execute(
        f"""SELECT COUNT(*) AS cantidad, COALESCE(SUM(total), 0) AS total FROM ventas
            WHERE estado = 'activa' AND {SQL_FECHA_LOCAL('fecha')} BETWEEN %(desde)s AND %(hasta)s""",
        params,
    )
    ventas = cur.fetchone()
    cur.execute(
        f"""SELECT COUNT(*) AS cantidad, COALESCE(SUM(total), 0) AS total FROM compras
            WHERE {SQL_FECHA_LOCAL('fecha')} BETWEEN %(desde)s AND %(hasta)s""",
        params,
    )
    compras = cur.fetchone()
    return {
        "ventas": {"cantidad": ventas["cantidad"], "total": float(ventas["total"])},
        "compras": {"cantidad": compras["cantidad"], "total": float(compras["total"])},
        "resultado": float(Decimal(ventas["total"]) - Decimal(compras["total"])),
    }


def balance_periodo(cur, desde, hasta) -> dict:
    ing_origen = agrupar_flujo(cur, SQL_FUENTES_INGRESOS, desde, hasta, "origen")
    egr_origen = agrupar_flujo(cur, SQL_FUENTES_EGRESOS, desde, hasta, "origen")
    total_ing, total_egr = total_de(ing_origen), total_de(egr_origen)
    return {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "ingresos": {
            "total": total_ing,
            "por_origen": _con_etiqueta(ing_origen, ORIGENES_INGRESO),
            "por_metodo": agrupar_flujo(cur, SQL_FUENTES_INGRESOS, desde, hasta, "metodo_pago"),
        },
        "egresos": {
            "total": total_egr,
            "por_origen": _con_etiqueta(egr_origen, ORIGENES_EGRESO),
            "por_metodo": agrupar_flujo(cur, SQL_FUENTES_EGRESOS, desde, hasta, "metodo_pago"),
        },
        "resultado": float(Decimal(str(total_ing)) - Decimal(str(total_egr))),
        "devengado": _devengado(cur, desde, hasta),
        "cuentas_por_cobrar": saldo_total_por_cobrar(cur),
        "cuentas_por_pagar": total_por_pagar(cur),
    }


def serie_diaria(cur, desde, hasta) -> list[dict]:
    cur.execute(
        f"""SELECT d::date AS fecha,
                   COALESCE(i.total, 0) AS ingresos,
                   COALESCE(e.total, 0) AS egresos,
                   COALESCE(i.total, 0) - COALESCE(e.total, 0) AS neto
            FROM generate_series(%(desde)s::date, %(hasta)s::date, INTERVAL '1 day') d
            LEFT JOIN (SELECT fecha, SUM(monto) AS total FROM ({SQL_FUENTES_INGRESOS}) x
                       GROUP BY fecha) i ON i.fecha = d::date
            LEFT JOIN (SELECT fecha, SUM(monto) AS total FROM ({SQL_FUENTES_EGRESOS}) y
                       GROUP BY fecha) e ON e.fecha = d::date
            ORDER BY 1""",
        parametros_periodo(desde, hasta),
    )
    return filas_a_lista(cur.fetchall())
