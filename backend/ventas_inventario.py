"""Gestión de stock de inventario para RF-05.

Responsabilidad:
  - verificar_stock  → confirma que haya unidades suficientes antes de crear la venta.
  - descontar_stock  → SALIDA de stock por cada ítem al confirmar la venta.
  - revertir_stock   → ENTRADA de stock por cada ítem al anular una venta.

Desde la Gestión de inventario, descontar/revertir delegan en
inventario_movimientos, que actualiza productos.stock y deja el registro en el
kardex (movimientos_inventario) con referencia a la venta.

Todas las funciones reciben un cursor activo y operan dentro de la transacción
del llamador; el commit/rollback es responsabilidad de ventas_registro y ventas_anulacion.
"""
from inventario_movimientos import (
    MOTIVO_ANULACION_VENTA, MOTIVO_VENTA, registrar_entrada, registrar_salida,
)


def verificar_stock(cur, items: list[dict]) -> str | None:
    """
    Comprueba que cada producto tenga stock suficiente (sumando ítems repetidos).
    Retorna el primer mensaje de error encontrado, o None si todo es válido.
    """
    requerido: dict[int, int] = {}
    for item in items:
        requerido[item["producto_id"]] = requerido.get(item["producto_id"], 0) + item["cantidad"]

    for producto_id, cantidad in requerido.items():
        cur.execute(
            "SELECT nombre, stock FROM productos WHERE id = %s AND activo = TRUE",
            (producto_id,),
        )
        producto = cur.fetchone()
        if not producto:
            return f"Producto ID {producto_id} no encontrado o inactivo."
        if producto["stock"] < cantidad:
            return (
                f"Stock insuficiente para '{producto['nombre']}': "
                f"disponible {producto['stock']}, solicitado {cantidad}."
            )
    return None


def descontar_stock(cur, items: list[dict], venta_id: int, usuario_id: int, numero: str = "") -> None:
    """Registra una salida de inventario por cada ítem de la venta."""
    for item in items:
        registrar_salida(cur, item["producto_id"], item["cantidad"], MOTIVO_VENTA, usuario_id,
                         referencia_tipo="venta", referencia_id=venta_id,
                         notas=f"Venta {numero}".strip())


def revertir_stock(cur, venta_id: int, usuario_id: int, numero: str = "") -> None:
    """Registra una entrada de inventario por cada ítem al anular la venta."""
    cur.execute(
        "SELECT producto_id, cantidad FROM detalle_ventas WHERE venta_id = %s ORDER BY id",
        (venta_id,),
    )
    for detalle in cur.fetchall():
        registrar_entrada(cur, detalle["producto_id"], detalle["cantidad"],
                          MOTIVO_ANULACION_VENTA, usuario_id,
                          referencia_tipo="venta", referencia_id=venta_id,
                          notas=f"Anulación de venta {numero}".strip())
