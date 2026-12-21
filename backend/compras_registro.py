"""Registro de compras directas (sin orden previa) con ENTRADA automática de inventario.

Responsabilidad: validar el proveedor opcional, ingresar la mercadería
(compras_actualizacion_inventario) y registrar la condición de pago
(proveedores_compras) en una sola transacción. Si algo falla, nada se guarda.

Compatibilidad: el formato anterior {proveedor, notas, items} sigue funcionando
(compra al contado, proveedor como texto libre).
"""
from compras_actualizacion_inventario import ingresar_mercaderia
from proveedores_compras import obtener_proveedor_para_compra, vincular_compra_proveedor


def crear_compra(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()
    proveedor = None
    nombre_proveedor = datos["proveedor"]
    if datos.get("proveedor_id"):
        proveedor = obtener_proveedor_para_compra(cur, datos["proveedor_id"])
        nombre_proveedor = proveedor["razon_social"]

    compra = ingresar_mercaderia(cur, usuario_id, nombre_proveedor, datos["notas"], datos["items"])
    compra.update(vincular_compra_proveedor(
        cur, compra["id"], proveedor, None, datos["condicion_pago"],
        datos.get("metodo_pago"), datos.get("fecha_vencimiento"),
    ))
    db.commit()
    return compra
