"""Registro de nuevas ventas para RF-05.

Responsabilidad: crear una venta y su detalle de forma atómica (una sola
transacción). Si cualquier paso falla, la transacción queda sin commit y
el llamador (ventas_rutas) hace el rollback.

Flujo:
  1. Verificar stock disponible para todos los ítems.
  2. Calcular totales y número de venta único.
  3. INSERT en ventas (cabecera).
  4. INSERT en detalle_ventas (una fila por ítem).
  5. SALIDA de stock por ítem (inventario_movimientos → kardex).
  6. Vínculo con el cliente y pago inicial, si se envió cliente_id (RF-07).
  7. COMMIT.
"""
import secrets
from datetime import datetime

from clientes_ventas import vincular_venta_cliente
from ventas_calculos import calcular_subtotal_item, calcular_totales
from ventas_inventario import descontar_stock, verificar_stock


def _generar_numero() -> str:
    """Genera un número de venta único: V-YYYYMMDD-XXXXXX (hex)."""
    return f"V-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def crear_venta(db, usuario_id: int, data: dict) -> dict:
    """
    Crea la venta y su detalle en una sola transacción.
    Lanza ValueError si hay problemas de stock o datos.
    Lanza Exception genérica ante fallo de BD (el llamador hace rollback).
    """
    items = [
        {
            "producto_id":     int(item["producto_id"]),
            "cantidad":        int(item["cantidad"]),
            "precio_unitario": float(item["precio_unitario"]),
            "descuento_item":  float(item.get("descuento_item", 0)),
        }
        for item in data["items"]
    ]
    metodo_pago      = data["metodo_pago"]
    descuento_global = float(data.get("descuento", 0))
    notas            = data.get("notas", "").strip()

    cur = db.cursor()

    error_stock = verificar_stock(cur, items)
    if error_stock:
        raise ValueError(error_stock)

    totales = calcular_totales(items, descuento_global)
    numero  = _generar_numero()

    cur.execute(
        """INSERT INTO ventas
               (numero, usuario_id, subtotal, descuento, impuesto, total, metodo_pago, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (
            numero, usuario_id,
            totales["subtotal"], totales["descuento"],
            totales["impuesto"], totales["total"],
            metodo_pago, notas,
        ),
    )
    venta_id = cur.fetchone()["id"]

    for item in items:
        sub_item = calcular_subtotal_item(
            item["precio_unitario"],
            item["cantidad"],
            item["descuento_item"],
        )
        cur.execute(
            """INSERT INTO detalle_ventas
                   (venta_id, producto_id, cantidad, precio_unitario, descuento_item, subtotal_item)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (
                venta_id, item["producto_id"],
                item["cantidad"], item["precio_unitario"],
                item["descuento_item"], sub_item,
            ),
        )

    descontar_stock(cur, items, venta_id, usuario_id, numero)
    cliente = vincular_venta_cliente(cur, venta_id, totales["total"], data, usuario_id)
    db.commit()

    return {"id": venta_id, "numero": numero, **totales, "cliente": cliente}
