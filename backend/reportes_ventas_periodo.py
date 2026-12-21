"""Reporte: Ventas por período (RF-10).

Responsabilidad: totales de ventas agrupados por día, semana o mes, por método
de pago y por condición (contado/crédito), leídos de la tabla ventas. Sólo
suman las ventas activas; las anuladas se informan aparte.
"""
from decimal import Decimal

from fechas_periodo import SQL_FECHA_LOCAL, parametros_periodo
from reportes_formato import columna, dato, porcentaje, reporte, subtitulo_periodo, tabla
from serializacion_json import filas_a_lista
from ventas_metodo_pago import etiqueta as etiqueta_metodo

AGRUPACIONES = {
    "dia": SQL_FECHA_LOCAL("v.fecha"),
    "semana": f"date_trunc('week', {SQL_FECHA_LOCAL('v.fecha')})::date",
    "mes": f"date_trunc('month', {SQL_FECHA_LOCAL('v.fecha')})::date",
}
_FILTRO = f"{SQL_FECHA_LOCAL('v.fecha')} BETWEEN %(desde)s AND %(hasta)s"


def generar(cur, desde, hasta, agrupar: str = "dia") -> dict:
    agrupar = agrupar if agrupar in AGRUPACIONES else "dia"
    params = parametros_periodo(desde, hasta)

    cur.execute(
        f"""SELECT {AGRUPACIONES[agrupar]} AS periodo,
                   COUNT(*) FILTER (WHERE v.estado = 'activa')  AS ventas,
                   COUNT(*) FILTER (WHERE v.estado = 'anulada') AS anuladas,
                   COALESCE(SUM(v.subtotal)  FILTER (WHERE v.estado = 'activa'), 0) AS subtotal,
                   COALESCE(SUM(v.descuento) FILTER (WHERE v.estado = 'activa'), 0) AS descuento,
                   COALESCE(SUM(v.impuesto)  FILTER (WHERE v.estado = 'activa'), 0) AS impuesto,
                   COALESCE(SUM(v.total)     FILTER (WHERE v.estado = 'activa'), 0) AS total
            FROM ventas v WHERE {_FILTRO}
            GROUP BY 1 ORDER BY 1""",
        params,
    )
    por_periodo = filas_a_lista(cur.fetchall())
    for fila in por_periodo:
        fila["ticket_promedio"] = round(fila["total"] / fila["ventas"], 2) if fila["ventas"] else 0

    cur.execute(
        f"""SELECT v.metodo_pago, COUNT(*) AS ventas, COALESCE(SUM(v.total), 0) AS total
            FROM ventas v WHERE v.estado = 'activa' AND {_FILTRO}
            GROUP BY v.metodo_pago ORDER BY total DESC""",
        params,
    )
    por_metodo = filas_a_lista(cur.fetchall())

    cur.execute(
        f"""SELECT COALESCE(vc.condicion_pago, 'contado') AS condicion,
                   COUNT(*) AS ventas, COALESCE(SUM(v.total), 0) AS total
            FROM ventas v LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
            WHERE v.estado = 'activa' AND {_FILTRO}
            GROUP BY 1 ORDER BY total DESC""",
        params,
    )
    por_condicion = filas_a_lista(cur.fetchall())

    def suma(clave):
        return float(sum((Decimal(str(f[clave])) for f in por_periodo), Decimal("0")))

    total, ventas = suma("total"), int(suma("ventas"))
    for fila in por_metodo:
        fila["metodo"] = etiqueta_metodo(fila.pop("metodo_pago"))
        fila["porcentaje"] = porcentaje(fila["total"], total)
    for fila in por_condicion:
        fila["condicion"] = "Crédito" if fila["condicion"] == "credito" else "Contado"
        fila["porcentaje"] = porcentaje(fila["total"], total)

    ticket = round(total / ventas, 2) if ventas else 0
    nombre_grupo = {"dia": "Día", "semana": "Semana (desde)", "mes": "Mes"}[agrupar]
    return reporte(
        "ventas", "Reporte de ventas por período", subtitulo_periodo(desde, hasta),
        [dato("Total vendido", total, "moneda"), dato("Ventas activas", ventas, "entero"),
         dato("Ticket promedio", ticket, "moneda"), dato("Descuentos", suma("descuento"), "moneda"),
         dato("Ventas anuladas", int(suma("anuladas")), "entero")],
        [
            tabla(f"Ventas por {nombre_grupo.lower()}", [
                columna("periodo", nombre_grupo, "fecha"), columna("ventas", "Ventas", "entero"),
                columna("anuladas", "Anuladas", "entero"), columna("subtotal", "Subtotal", "moneda"),
                columna("descuento", "Descuento", "moneda"), columna("impuesto", "Impuesto", "moneda"),
                columna("total", "Total", "moneda"), columna("ticket_promedio", "Ticket prom.", "moneda"),
            ], por_periodo, {"periodo": "Total", "ventas": ventas, "anuladas": int(suma("anuladas")),
                             "subtotal": suma("subtotal"), "descuento": suma("descuento"),
                             "impuesto": suma("impuesto"), "total": total, "ticket_promedio": ticket}),
            tabla("Por método de pago", [
                columna("metodo", "Método"), columna("ventas", "Ventas", "entero"),
                columna("total", "Total", "moneda"), columna("porcentaje", "% del total", "porcentaje"),
            ], por_metodo),
            tabla("Por condición de pago", [
                columna("condicion", "Condición"), columna("ventas", "Ventas", "entero"),
                columna("total", "Total", "moneda"), columna("porcentaje", "% del total", "porcentaje"),
            ], por_condicion),
        ],
    )
