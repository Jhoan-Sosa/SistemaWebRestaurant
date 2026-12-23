"""Consultas de los indicadores (KPIs) propios del panel principal.

Trasladado desde panel_indicadores.py (la parte SQL). Los KPIs que pertenecen
a otro dominio (por cobrar, por pagar, stock bajo) los calculan sus servicios.
"""


def total_ventas_hoy(cur) -> float:
    cur.execute("""
        SELECT COALESCE(SUM(total), 0) AS total FROM ventas
        WHERE estado = 'activa' AND fecha >= date_trunc('day', NOW())
    """)
    return float(cur.fetchone()["total"])


def contar_productos_activos(cur) -> int:
    cur.execute("SELECT COUNT(*) AS n FROM productos WHERE activo = TRUE")
    return cur.fetchone()["n"]


def contar_clientes_activos(cur) -> int:
    cur.execute("SELECT COUNT(*) AS n FROM clientes WHERE activo = TRUE")
    return cur.fetchone()["n"]
