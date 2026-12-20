"""Registro de compras con ENTRADA automática de inventario.

Responsabilidad: crear la compra, su detalle y una entrada de stock por cada
ítem (motivo 'compra', referencia a compras.id) en una sola transacción.
Si un producto no existe o está inactivo, nada se guarda.
"""
import secrets
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from inventario_movimientos import MOTIVO_COMPRA, registrar_entrada


def _generar_numero() -> str:
    return f"C-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _subtotal(costo: float, cantidad: int) -> Decimal:
    return (Decimal(str(costo)) * cantidad).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def crear_compra(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()

    for item in datos["items"]:
        cur.execute("SELECT nombre, activo FROM productos WHERE id = %s", (item["producto_id"],))
        prod = cur.fetchone()
        if not prod:
            raise ValueError(f"Producto ID {item['producto_id']} no encontrado.")
        if not prod["activo"]:
            raise ValueError(f"El producto '{prod['nombre']}' está dado de baja.")

    total = sum((_subtotal(i["costo_unitario"], i["cantidad"]) for i in datos["items"]), Decimal("0"))
    numero = _generar_numero()
    cur.execute(
        """INSERT INTO compras (numero, usuario_id, proveedor, total, notas)
           VALUES (%s, %s, %s, %s, %s) RETURNING id""",
        (numero, usuario_id, datos["proveedor"], total, datos["notas"]),
    )
    compra_id = cur.fetchone()["id"]

    for item in datos["items"]:
        cur.execute(
            """INSERT INTO detalle_compras (compra_id, producto_id, cantidad, costo_unitario, subtotal)
               VALUES (%s, %s, %s, %s, %s)""",
            (compra_id, item["producto_id"], item["cantidad"], item["costo_unitario"],
             _subtotal(item["costo_unitario"], item["cantidad"])),
        )
        registrar_entrada(cur, item["producto_id"], item["cantidad"], MOTIVO_COMPRA, usuario_id,
                          referencia_tipo="compra", referencia_id=compra_id,
                          notas=f"Compra {numero}")

    db.commit()
    return {"id": compra_id, "numero": numero, "total": float(total)}
