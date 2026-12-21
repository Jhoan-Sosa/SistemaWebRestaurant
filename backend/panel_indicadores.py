"""Indicadores (KPIs) del panel principal.

Responsabilidad: calcular los valores que muestra el panel a partir de los
datos reales: ventas activas de hoy, productos activos, clientes activos,
saldo por cobrar, saldo por pagar a proveedores y cantidad de productos con
stock bajo.
"""
from clientes_saldo import saldo_total_por_cobrar
from finanzas_cuentas_pagar import total_por_pagar
from inventario_alertas import contar_stock_bajo


def calcular_kpis(cur) -> dict:
    cur.execute("""
        SELECT COALESCE(SUM(total), 0) AS total FROM ventas
        WHERE estado = 'activa' AND fecha >= date_trunc('day', NOW())
    """)
    ventas_hoy = float(cur.fetchone()["total"])
    cur.execute("SELECT COUNT(*) AS n FROM productos WHERE activo = TRUE")
    productos = cur.fetchone()["n"]
    cur.execute("SELECT COUNT(*) AS n FROM clientes WHERE activo = TRUE")
    clientes = cur.fetchone()["n"]
    return {
        "ventas_hoy": ventas_hoy,
        "productos": productos,
        "clientes": clientes,
        "por_cobrar": saldo_total_por_cobrar(cur),
        "por_pagar": total_por_pagar(cur),
        "stock_bajo": contar_stock_bajo(cur),
    }
