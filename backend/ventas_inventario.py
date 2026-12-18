"""Gestión de stock de inventario para RF-05.

Responsabilidad:
  - verificar_stock  → confirma que haya unidades suficientes antes de crear la venta.
  - descontar_stock  → reduce el stock al confirmar la venta (dentro de la misma transacción).
  - revertir_stock   → restaura el stock al anular una venta (dentro de la misma transacción).

Todas las funciones reciben un cursor activo y operan dentro de la transacción
del llamador; el commit/rollback es responsabilidad de ventas_registro y ventas_anulacion.
"""


def verificar_stock(cur, items: list[dict]) -> str | None:
    """
    Comprueba que cada producto tenga stock suficiente.
    Retorna el primer mensaje de error encontrado, o None si todo es válido.
    """
    for item in items:
        cur.execute(
            "SELECT nombre, stock FROM productos WHERE id = %s AND activo = TRUE",
            (item["producto_id"],),
        )
        producto = cur.fetchone()
        if not producto:
            return f"Producto ID {item['producto_id']} no encontrado o inactivo."
        if producto["stock"] < item["cantidad"]:
            return (
                f"Stock insuficiente para '{producto['nombre']}': "
                f"disponible {producto['stock']}, solicitado {item['cantidad']}."
            )
    return None


def descontar_stock(cur, items: list[dict]) -> None:
    """Reduce el stock de cada producto al confirmar la venta."""
    for item in items:
        cur.execute(
            "UPDATE productos SET stock = stock - %s, actualizado_en = NOW() WHERE id = %s",
            (item["cantidad"], item["producto_id"]),
        )


def revertir_stock(cur, venta_id: int) -> None:
    """Restaura el stock de todos los productos al anular una venta."""
    cur.execute(
        "SELECT producto_id, cantidad FROM detalle_ventas WHERE venta_id = %s",
        (venta_id,),
    )
    for detalle in cur.fetchall():
        cur.execute(
            "UPDATE productos SET stock = stock + %s, actualizado_en = NOW() WHERE id = %s",
            (detalle["cantidad"], detalle["producto_id"]),
        )
