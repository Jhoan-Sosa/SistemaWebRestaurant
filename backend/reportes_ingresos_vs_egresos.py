"""Reporte: Ingresos vs egresos (RF-10).

Responsabilidad: presentar como reporte el balance del período de RF-09
(finanzas_balance): serie diaria con acumulado y desglose por origen. No
recalcula nada: reutiliza balance_periodo y serie_diaria.
"""
from decimal import Decimal

from finanzas_balance import balance_periodo, serie_diaria
from reportes_formato import columna, dato, porcentaje, reporte, subtitulo_periodo, tabla


def _por_origen(grupos: list[dict], total: float) -> list[dict]:
    return [{"origen": g["etiqueta"], "cantidad": g["cantidad"], "total": g["total"],
             "porcentaje": porcentaje(g["total"], total)} for g in grupos]


def generar(cur, desde, hasta) -> dict:
    balance = balance_periodo(cur, desde, hasta)
    serie = serie_diaria(cur, desde, hasta)
    acumulado = Decimal("0")
    for fila in serie:
        acumulado += Decimal(str(fila["neto"]))
        fila["acumulado"] = float(acumulado)

    ing, egr = balance["ingresos"]["total"], balance["egresos"]["total"]
    cols_origen = [columna("origen", "Origen"), columna("cantidad", "Movimientos", "entero"),
                   columna("total", "Total", "moneda"), columna("porcentaje", "%", "porcentaje")]
    return reporte(
        "ingresos-egresos", "Ingresos vs egresos", subtitulo_periodo(desde, hasta),
        [dato("Ingresos", ing, "moneda"), dato("Egresos", egr, "moneda"),
         dato("Resultado (flujo de caja)", balance["resultado"], "moneda"),
         dato("Ventas del período", balance["devengado"]["ventas"]["total"], "moneda"),
         dato("Compras del período", balance["devengado"]["compras"]["total"], "moneda"),
         dato("Cuentas por cobrar (hoy)", balance["cuentas_por_cobrar"], "moneda"),
         dato("Cuentas por pagar (hoy)", balance["cuentas_por_pagar"], "moneda")],
        [
            tabla("Movimiento diario", [
                columna("fecha", "Fecha", "fecha"), columna("ingresos", "Ingresos", "moneda"),
                columna("egresos", "Egresos", "moneda"), columna("neto", "Neto", "moneda"),
                columna("acumulado", "Acumulado", "moneda"),
            ], serie, {"fecha": "Total", "ingresos": ing, "egresos": egr,
                       "neto": balance["resultado"], "acumulado": balance["resultado"]}),
            tabla("Ingresos por origen", cols_origen, _por_origen(balance["ingresos"]["por_origen"], ing),
                  {"origen": "Total", "total": ing}),
            tabla("Egresos por origen", cols_origen, _por_origen(balance["egresos"]["por_origen"], egr),
                  {"origen": "Total", "total": egr}),
        ],
    )
