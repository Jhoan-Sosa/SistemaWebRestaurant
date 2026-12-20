"""Actualización (edición) de productos.

Responsabilidad: editar nombre, código, precio, categoría, descripción y stock
mínimo de un producto. Si se envía un `stock` distinto al actual, la
diferencia se registra como movimiento 'ajuste_manual' (entrada o salida)
para que el kardex cuadre siempre con el stock. Todo en una transacción.
"""
import psycopg2

from inventario_movimientos import MOTIVO_AJUSTE, registrar_entrada, registrar_salida
from productos_categorias import categoria_existe
from productos_stock_minimo import guardar_stock_minimo

_CAMPOS_EDITABLES = ("codigo", "nombre", "descripcion", "precio_unitario", "categoria")


def actualizar_producto(db, usuario_id: int, producto_id: int, datos: dict) -> None:
    cur = db.cursor()
    cur.execute("SELECT id, stock, activo FROM productos WHERE id = %s FOR UPDATE", (producto_id,))
    actual = cur.fetchone()
    if not actual:
        raise LookupError("Producto no encontrado.")
    if not actual["activo"]:
        raise ValueError("El producto está dado de baja; no se puede editar.")

    if "categoria" in datos and not categoria_existe(cur, datos["categoria"]):
        raise ValueError(f"La categoría '{datos['categoria']}' no existe.")

    campos = [c for c in _CAMPOS_EDITABLES if c in datos]
    if campos:
        asignaciones = ", ".join(f"{c} = %s" for c in campos)
        try:
            cur.execute(
                f"UPDATE productos SET {asignaciones}, actualizado_en = NOW() WHERE id = %s",
                [datos[c] for c in campos] + [producto_id],
            )
        except psycopg2.errors.UniqueViolation:
            db.rollback()
            raise ValueError(f"Ya existe un producto con el código '{datos.get('codigo')}'.")

    if "stock_minimo" in datos:
        guardar_stock_minimo(cur, producto_id, datos["stock_minimo"])

    if "stock" in datos:
        diferencia = datos["stock"] - actual["stock"]
        nota = "Ajuste desde la edición del producto"
        if diferencia > 0:
            registrar_entrada(cur, producto_id, diferencia, MOTIVO_AJUSTE, usuario_id, notas=nota)
        elif diferencia < 0:
            registrar_salida(cur, producto_id, -diferencia, MOTIVO_AJUSTE, usuario_id, notas=nota)

    db.commit()
