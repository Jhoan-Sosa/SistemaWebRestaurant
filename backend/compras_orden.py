"""Órdenes de compra a proveedores.

Responsabilidad: crear, editar y cancelar órdenes de compra. Una orden NO
mueve stock: el inventario sólo cambia al recibir la mercancía
(compras_recepcion). Cabecera + detalle se guardan en una sola transacción.

Reglas:
  - El proveedor y los productos deben estar activos.
  - Sólo se edita una orden 'pendiente' (sin recepciones).
  - Se cancela una orden 'pendiente' o 'parcial' (lo ya recibido se conserva).
"""
from decimal import Decimal

from compras_actualizacion_inventario import generar_numero, subtotal, verificar_productos_activos
from compras_modelo import ESTADOS_ORDEN_ABIERTA
from proveedores_compras import obtener_proveedor_para_compra


def _insertar_detalle(cur, orden_id: int, items: list[dict]) -> Decimal:
    total = Decimal("0")
    for item in items:
        sub = subtotal(item["costo_unitario"], item["cantidad"])
        cur.execute(
            """INSERT INTO detalle_ordenes_compra (orden_id, producto_id, cantidad, costo_unitario, subtotal)
               VALUES (%s, %s, %s, %s, %s)""",
            (orden_id, item["producto_id"], item["cantidad"], item["costo_unitario"], sub),
        )
        total += sub
    return total


def crear_orden(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()
    obtener_proveedor_para_compra(cur, datos["proveedor_id"])
    verificar_productos_activos(cur, datos["items"])
    numero = generar_numero("OC")
    cur.execute(
        """INSERT INTO ordenes_compra (numero, proveedor_id, usuario_id, fecha_entrega,
                                       condicion_pago, notas)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (numero, datos["proveedor_id"], usuario_id, datos["fecha_entrega"],
         datos["condicion_pago"], datos["notas"]),
    )
    orden_id = cur.fetchone()["id"]
    total = _insertar_detalle(cur, orden_id, datos["items"])
    cur.execute("UPDATE ordenes_compra SET total = %s WHERE id = %s", (total, orden_id))
    db.commit()
    return {"id": orden_id, "numero": numero, "total": float(total)}


def _bloquear_orden(cur, orden_id: int) -> dict:
    cur.execute("SELECT * FROM ordenes_compra WHERE id = %s FOR UPDATE", (orden_id,))
    orden = cur.fetchone()
    if not orden:
        raise LookupError("Orden de compra no encontrada.")
    return orden


def actualizar_orden(db, orden_id: int, datos: dict) -> dict:
    cur = db.cursor()
    orden = _bloquear_orden(cur, orden_id)
    if orden["estado"] != "pendiente":
        raise ValueError(f"Sólo se puede editar una orden pendiente (estado actual: {orden['estado']}).")
    obtener_proveedor_para_compra(cur, datos["proveedor_id"])
    verificar_productos_activos(cur, datos["items"])

    cur.execute("DELETE FROM detalle_ordenes_compra WHERE orden_id = %s", (orden_id,))
    total = _insertar_detalle(cur, orden_id, datos["items"])
    cur.execute(
        """UPDATE ordenes_compra SET proveedor_id = %s, fecha_entrega = %s, condicion_pago = %s,
                  notas = %s, total = %s, actualizado_en = NOW()
           WHERE id = %s""",
        (datos["proveedor_id"], datos["fecha_entrega"], datos["condicion_pago"],
         datos["notas"], total, orden_id),
    )
    db.commit()
    return {"id": orden_id, "numero": orden["numero"], "total": float(total)}


def cancelar_orden(db, orden_id: int, usuario_id: int, motivo: str) -> dict:
    cur = db.cursor()
    orden = _bloquear_orden(cur, orden_id)
    if orden["estado"] not in ESTADOS_ORDEN_ABIERTA:
        raise ValueError(f"La orden ya está '{orden['estado']}'; no se puede cancelar.")
    cur.execute(
        """UPDATE ordenes_compra SET estado = 'cancelada', cancelada_en = NOW(),
                  cancelada_por = %s, motivo_cancelacion = %s, actualizado_en = NOW()
           WHERE id = %s""",
        (usuario_id, motivo, orden_id),
    )
    db.commit()
    return {"id": orden_id, "numero": orden["numero"],
            "recepciones_conservadas": orden["estado"] == "parcial"}
