"""Umbral de stock mínimo por producto.

Responsabilidad: guardar o quitar el umbral propio de un producto en
productos_stock_minimo (None = usar el umbral global). Opera dentro de la
transacción del llamador (no hace commit).
"""


def guardar_stock_minimo(cur, producto_id: int, stock_minimo: int | None) -> None:
    if stock_minimo is None:
        cur.execute("DELETE FROM productos_stock_minimo WHERE producto_id = %s", (producto_id,))
        return
    cur.execute(
        """INSERT INTO productos_stock_minimo (producto_id, stock_minimo) VALUES (%s, %s)
           ON CONFLICT (producto_id) DO UPDATE SET stock_minimo = EXCLUDED.stock_minimo""",
        (producto_id, stock_minimo),
    )
