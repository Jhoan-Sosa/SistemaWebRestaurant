"""Recepción de mercancía de una orden de compra.

Responsabilidad: registrar lo que llegó de una orden (total o parcial) en UNA
transacción:
  1. bloquea la orden (FOR UPDATE) para que dos recepciones simultáneas no
     superen lo pedido;
  2. ingresa la mercadería al inventario (compras_actualizacion_inventario →
     compra + detalle + entradas de stock en el kardex);
  3. acumula cantidad_recibida en el detalle de la orden;
  4. registra proveedor, orden y condición de pago (proveedores_compras);
  5. actualiza el estado de la orden: 'parcial' o 'recibida'.
"""
from compras_actualizacion_inventario import ingresar_mercaderia
from compras_modelo import ESTADOS_ORDEN_ABIERTA
from proveedores_compras import obtener_proveedor_para_compra, vincular_compra_proveedor


def recibir_orden(db, usuario_id: int, orden_id: int, datos: dict) -> dict:
    cur = db.cursor()
    cur.execute("SELECT * FROM ordenes_compra WHERE id = %s FOR UPDATE", (orden_id,))
    orden = cur.fetchone()
    if not orden:
        raise LookupError("Orden de compra no encontrada.")
    if orden["estado"] not in ESTADOS_ORDEN_ABIERTA:
        raise ValueError(f"La orden está '{orden['estado']}'; no admite recepciones.")

    cur.execute(
        """SELECT d.id, d.producto_id, d.cantidad, d.cantidad_recibida, d.costo_unitario,
                  p.nombre
           FROM detalle_ordenes_compra d JOIN productos p ON p.id = d.producto_id
           WHERE d.orden_id = %s""",
        (orden_id,),
    )
    pedido = {d["producto_id"]: d for d in cur.fetchall()}

    items = []
    for item in datos["items"]:
        linea = pedido.get(item["producto_id"])
        if not linea:
            raise ValueError(f"El producto ID {item['producto_id']} no pertenece a la orden {orden['numero']}.")
        pendiente = linea["cantidad"] - linea["cantidad_recibida"]
        if item["cantidad"] > pendiente:
            raise ValueError(f"'{linea['nombre']}': se recibirían {item['cantidad']} pero sólo "
                             f"quedan {pendiente} por recibir.")
        costo = item["costo_unitario"]
        items.append({
            "producto_id": item["producto_id"],
            "cantidad": item["cantidad"],
            "costo_unitario": float(linea["costo_unitario"]) if costo is None else costo,
        })

    proveedor = obtener_proveedor_para_compra(cur, orden["proveedor_id"], exigir_activo=False)
    notas = datos["notas"] or f"Recepción de la orden {orden['numero']}"
    compra = ingresar_mercaderia(cur, usuario_id, proveedor["razon_social"], notas, items)

    for item in items:
        cur.execute(
            """UPDATE detalle_ordenes_compra SET cantidad_recibida = cantidad_recibida + %s
               WHERE orden_id = %s AND producto_id = %s""",
            (item["cantidad"], orden_id, item["producto_id"]),
        )

    compra.update(vincular_compra_proveedor(
        cur, compra["id"], proveedor, orden_id, orden["condicion_pago"],
        datos.get("metodo_pago"), datos.get("fecha_vencimiento"),
    ))

    cur.execute(
        """SELECT BOOL_AND(cantidad_recibida = cantidad) AS completa
           FROM detalle_ordenes_compra WHERE orden_id = %s""",
        (orden_id,),
    )
    estado = "recibida" if cur.fetchone()["completa"] else "parcial"
    cur.execute("UPDATE ordenes_compra SET estado = %s, actualizado_en = NOW() WHERE id = %s",
                (estado, orden_id))
    db.commit()
    return {"orden_id": orden_id, "orden_numero": orden["numero"], "estado_orden": estado,
            "compra": compra}
