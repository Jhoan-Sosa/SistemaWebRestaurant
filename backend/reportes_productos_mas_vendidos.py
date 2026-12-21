"""Reporte: Productos más vendidos (RF-10).

Responsabilidad: ranking de productos por unidades vendidas en el período
(detalle_ventas de ventas ACTIVAS) y resumen por categoría. El importe es el
subtotal de cada ítem (antes del descuento global de la venta).
"""
from decimal import Decimal

from fechas_periodo import SQL_FECHA_LOCAL, parametros_periodo
from reportes_formato import columna, dato, porcentaje, reporte, subtitulo_periodo, tabla
from serializacion_json import filas_a_lista

_BASE = f"""
    FROM detalle_ventas d
    JOIN ventas v ON v.id = d.venta_id
    JOIN productos p ON p.id = d.producto_id
    WHERE v.estado = 'activa' AND {SQL_FECHA_LOCAL('v.fecha')} BETWEEN %(desde)s AND %(hasta)s
"""


def generar(cur, desde, hasta, limite: int = 20) -> dict:
    params = {**parametros_periodo(desde, hasta), "limite": limite}

    cur.execute(f"SELECT COALESCE(SUM(d.cantidad), 0) AS unidades, COALESCE(SUM(d.subtotal_item), 0) AS importe {_BASE}",
                params)
    totales = cur.fetchone()
    total_unidades, total_importe = int(totales["unidades"]), Decimal(str(totales["importe"]))

    cur.execute(
        f"""SELECT p.codigo, p.nombre, p.categoria,
                   SUM(d.cantidad) AS cantidad, SUM(d.subtotal_item) AS importe,
                   COUNT(DISTINCT v.id) AS ventas
            {_BASE}
            GROUP BY p.id, p.codigo, p.nombre, p.categoria
            ORDER BY cantidad DESC, importe DESC, p.nombre
            LIMIT %(limite)s""",
        params,
    )
    ranking = filas_a_lista(cur.fetchall())
    for pos, fila in enumerate(ranking, 1):
        fila["puesto"] = pos
        fila["porcentaje"] = porcentaje(fila["importe"], total_importe)

    cur.execute(
        f"""SELECT p.categoria, COUNT(DISTINCT p.id) AS productos,
                   SUM(d.cantidad) AS cantidad, SUM(d.subtotal_item) AS importe
            {_BASE}
            GROUP BY p.categoria ORDER BY importe DESC""",
        params,
    )
    por_categoria = filas_a_lista(cur.fetchall())
    for fila in por_categoria:
        fila["porcentaje"] = porcentaje(fila["importe"], total_importe)

    lider = ranking[0]["nombre"] if ranking else "-"
    return reporte(
        "productos-mas-vendidos", "Productos más vendidos", subtitulo_periodo(desde, hasta),
        [dato("Unidades vendidas", total_unidades, "entero"),
         dato("Importe vendido", float(total_importe), "moneda"),
         dato("Productos distintos", sum(f["productos"] for f in por_categoria), "entero"),
         dato("Más vendido", lider)],
        [
            tabla(f"Top {limite} por unidades", [
                columna("puesto", "#", "entero"), columna("codigo", "Código"),
                columna("nombre", "Producto"), columna("categoria", "Categoría"),
                columna("cantidad", "Unidades", "entero"), columna("ventas", "Nº ventas", "entero"),
                columna("importe", "Importe", "moneda"), columna("porcentaje", "% importe", "porcentaje"),
            ], ranking),
            tabla("Por categoría", [
                columna("categoria", "Categoría"), columna("productos", "Productos", "entero"),
                columna("cantidad", "Unidades", "entero"), columna("importe", "Importe", "moneda"),
                columna("porcentaje", "% importe", "porcentaje"),
            ], por_categoria, {"categoria": "Total", "cantidad": total_unidades,
                               "importe": float(total_importe), "porcentaje": 100 if total_importe else 0}),
        ],
    )
