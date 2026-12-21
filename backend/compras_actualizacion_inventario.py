"""Ingreso de mercadería al inventario (compras directas y recepciones de órdenes).

Responsabilidad: ÚNICO punto que convierte una compra en stock. Inserta el
documento en `compras` + `detalle_compras` y registra una ENTRADA de inventario
por ítem (motivo 'compra', referencia a compras.id) reutilizando
inventario_movimientos.registrar_entrada (no se duplica la lógica de kardex).

Trabaja dentro de la transacción del llamador (no hace commit): la compra
directa (compras_registro) y la recepción de una orden (compras_recepcion)
confirman todo junto o nada.
"""
import secrets
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from inventario_movimientos import MOTIVO_COMPRA, registrar_entrada


def generar_numero(prefijo: str) -> str:
    return f"{prefijo}-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def subtotal(costo, cantidad: int) -> Decimal:
    return (Decimal(str(costo)) * cantidad).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def verificar_productos_activos(cur, items: list[dict]) -> None:
    """Lanza ValueError si algún producto no existe o está dado de baja."""
    for item in items:
        cur.execute("SELECT nombre, activo FROM productos WHERE id = %s", (item["producto_id"],))
        prod = cur.fetchone()
        if not prod:
            raise ValueError(f"Producto ID {item['producto_id']} no encontrado.")
        if not prod["activo"]:
            raise ValueError(f"El producto '{prod['nombre']}' está dado de baja.")


def ingresar_mercaderia(cur, usuario_id: int, proveedor: str, notas: str,
                        items: list[dict]) -> dict:
    """
    items: [{producto_id, cantidad, costo_unitario}]. Crea la compra, su detalle
    y las entradas de stock. Devuelve {id, numero, total}. Sin commit.
    """
    verificar_productos_activos(cur, items)
    total = sum((subtotal(i["costo_unitario"], i["cantidad"]) for i in items), Decimal("0"))
    numero = generar_numero("C")
    cur.execute(
        """INSERT INTO compras (numero, usuario_id, proveedor, total, notas)
           VALUES (%s, %s, %s, %s, %s) RETURNING id""",
        (numero, usuario_id, proveedor, total, notas),
    )
    compra_id = cur.fetchone()["id"]

    for item in items:
        cur.execute(
            """INSERT INTO detalle_compras (compra_id, producto_id, cantidad, costo_unitario, subtotal)
               VALUES (%s, %s, %s, %s, %s)""",
            (compra_id, item["producto_id"], item["cantidad"], item["costo_unitario"],
             subtotal(item["costo_unitario"], item["cantidad"])),
        )
        registrar_entrada(cur, item["producto_id"], item["cantidad"], MOTIVO_COMPRA, usuario_id,
                          referencia_tipo="compra", referencia_id=compra_id,
                          notas=f"Compra {numero}")

    return {"id": compra_id, "numero": numero, "total": float(total)}
