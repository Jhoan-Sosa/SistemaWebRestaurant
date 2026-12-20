"""Eliminación de productos (baja lógica).

Responsabilidad: dar de baja un producto (activo = FALSE) sin borrar la fila.
Se usa baja lógica porque detalle_ventas, detalle_compras y
movimientos_inventario referencian al producto: un DELETE físico rompería el
historial de ventas (RF-05) y el kardex. El producto deja de aparecer en el
catálogo y en el punto de venta, pero su historial se conserva.
También permite reactivar un producto dado de baja.
"""


def eliminar_producto(db, producto_id: int) -> dict:
    cur = db.cursor()
    cur.execute(
        """UPDATE productos SET activo = FALSE, actualizado_en = NOW()
           WHERE id = %s AND activo = TRUE RETURNING id, nombre""",
        (producto_id,),
    )
    fila = cur.fetchone()
    if not fila:
        cur.execute("SELECT 1 FROM productos WHERE id = %s", (producto_id,))
        if not cur.fetchone():
            raise LookupError("Producto no encontrado.")
        raise ValueError("El producto ya estaba dado de baja.")
    db.commit()
    return {"id": fila["id"], "nombre": fila["nombre"]}


def reactivar_producto(db, producto_id: int) -> dict:
    cur = db.cursor()
    cur.execute(
        """UPDATE productos SET activo = TRUE, actualizado_en = NOW()
           WHERE id = %s RETURNING id, nombre""",
        (producto_id,),
    )
    fila = cur.fetchone()
    if not fila:
        raise LookupError("Producto no encontrado.")
    db.commit()
    return {"id": fila["id"], "nombre": fila["nombre"]}
