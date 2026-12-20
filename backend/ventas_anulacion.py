"""Anulación de ventas para RF-05.

Responsabilidad: marcar una venta como 'anulada' y revertir el stock
de forma atómica. El commit/rollback es responsabilidad del llamador (ventas_rutas).

Restricciones:
  - Sólo se pueden anular ventas en estado 'activa'.
  - Al anular, se restaura el stock de todos los productos del detalle
    (entradas 'anulacion_venta' en el kardex).
  - Si la venta tenía cliente (RF-07), su saldo se recalcula solo: la venta
    anulada deja de sumar. Se informa el monto ya pagado para devolverlo.
  - La fila de la venta se bloquea (FOR UPDATE) para evitar doble anulación.
"""
from clientes_ventas import info_anulacion_cliente
from ventas_inventario import revertir_stock


def anular_venta(db, venta_id: int, usuario_id: int) -> dict:
    """
    Anula una venta y revierte el stock en una sola transacción.
    Lanza ValueError si la venta no existe o ya está anulada.
    """
    cur = db.cursor()

    cur.execute("SELECT id, estado, numero FROM ventas WHERE id = %s FOR UPDATE", (venta_id,))
    venta = cur.fetchone()
    if not venta:
        raise ValueError("Venta no encontrada.")
    if venta["estado"] == "anulada":
        raise ValueError(f"La venta {venta['numero']} ya está anulada.")

    revertir_stock(cur, venta_id, usuario_id, venta["numero"])
    cliente = info_anulacion_cliente(cur, venta_id)

    cur.execute(
        """UPDATE ventas
           SET estado = 'anulada', anulado_en = NOW(), anulado_por = %s
           WHERE id = %s""",
        (usuario_id, venta_id),
    )
    db.commit()

    return {"ok": True, "id": venta_id, "numero": venta["numero"], "estado": "anulada",
            "cliente": cliente}
