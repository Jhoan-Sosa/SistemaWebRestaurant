"""Consultas SQL de los reportes (RF-10).

Trasladado del SQL de reportes_ventas_periodo.py, reportes_productos_mas_vendidos.py
y reportes_estado_inventario.py. Sólo lectura. Las fechas se agrupan por día
local del negocio (fechas_repository.SQL_FECHA_LOCAL).
"""
from src.repository.base_repository import filas_a_lista
from src.repository.fechas_repository import SQL_FECHA_LOCAL, parametros_periodo

# ---- ventas por período -------------------------------------------------

AGRUPACIONES = {
    "dia": SQL_FECHA_LOCAL("v.fecha"),
    "semana": f"date_trunc('week', {SQL_FECHA_LOCAL('v.fecha')})::date",
    "mes": f"date_trunc('month', {SQL_FECHA_LOCAL('v.fecha')})::date",
}
_FILTRO = f"{SQL_FECHA_LOCAL('v.fecha')} BETWEEN %(desde)s AND %(hasta)s"


def ventas_por_periodo(cur, agrupar: str, desde, hasta) -> list[dict]:
    """Activas y anuladas por día/semana/mes (`agrupar` ya validado contra AGRUPACIONES)."""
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
        parametros_periodo(desde, hasta),
    )
    return filas_a_lista(cur.fetchall())


def ventas_por_metodo(cur, desde, hasta) -> list[dict]:
    cur.execute(
        f"""SELECT v.metodo_pago, COUNT(*) AS ventas, COALESCE(SUM(v.total), 0) AS total
            FROM ventas v WHERE v.estado = 'activa' AND {_FILTRO}
            GROUP BY v.metodo_pago ORDER BY total DESC""",
        parametros_periodo(desde, hasta),
    )
    return filas_a_lista(cur.fetchall())


def ventas_por_condicion(cur, desde, hasta) -> list[dict]:
    cur.execute(
        f"""SELECT COALESCE(vc.condicion_pago, 'contado') AS condicion,
                   COUNT(*) AS ventas, COALESCE(SUM(v.total), 0) AS total
            FROM ventas v LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
            WHERE v.estado = 'activa' AND {_FILTRO}
            GROUP BY 1 ORDER BY total DESC""",
        parametros_periodo(desde, hasta),
    )
    return filas_a_lista(cur.fetchall())


# ---- productos más vendidos ---------------------------------------------

_BASE_VENDIDOS = f"""
    FROM detalle_ventas d
    JOIN ventas v ON v.id = d.venta_id
    JOIN productos p ON p.id = d.producto_id
    WHERE v.estado = 'activa' AND {SQL_FECHA_LOCAL('v.fecha')} BETWEEN %(desde)s AND %(hasta)s
"""


def vendidos_totales(cur, desde, hasta):
    cur.execute(f"SELECT COALESCE(SUM(d.cantidad), 0) AS unidades, COALESCE(SUM(d.subtotal_item), 0) AS importe {_BASE_VENDIDOS}",
                parametros_periodo(desde, hasta))
    return cur.fetchone()


def vendidos_ranking(cur, desde, hasta, limite: int) -> list[dict]:
    cur.execute(
        f"""SELECT p.codigo, p.nombre, p.categoria,
                   SUM(d.cantidad) AS cantidad, SUM(d.subtotal_item) AS importe,
                   COUNT(DISTINCT v.id) AS ventas
            {_BASE_VENDIDOS}
            GROUP BY p.id, p.codigo, p.nombre, p.categoria
            ORDER BY cantidad DESC, importe DESC, p.nombre
            LIMIT %(limite)s""",
        {**parametros_periodo(desde, hasta), "limite": limite},
    )
    return filas_a_lista(cur.fetchall())


def vendidos_por_categoria(cur, desde, hasta) -> list[dict]:
    cur.execute(
        f"""SELECT p.categoria, COUNT(DISTINCT p.id) AS productos,
                   SUM(d.cantidad) AS cantidad, SUM(d.subtotal_item) AS importe
            {_BASE_VENDIDOS}
            GROUP BY p.categoria ORDER BY importe DESC""",
        parametros_periodo(desde, hasta),
    )
    return filas_a_lista(cur.fetchall())


# ---- estado de inventario -----------------------------------------------

def ultimo_costo_por_producto(cur) -> dict[int, float]:
    cur.execute("""
        SELECT DISTINCT ON (d.producto_id) d.producto_id, d.costo_unitario
        FROM detalle_compras d JOIN compras c ON c.id = d.compra_id
        ORDER BY d.producto_id, c.fecha DESC, d.id DESC
    """)
    return {f["producto_id"]: float(f["costo_unitario"]) for f in cur.fetchall()}
