"""Validaciones de entrada para el registro de compras.

Responsabilidad: validar proveedor, notas e ítems (producto, cantidad, costo)
de una compra antes de registrarla. No accede a BD.
"""
from validaciones_comunes import es_entero, es_numero, texto, validar_largo


def validar_nueva_compra(data: dict) -> tuple[str | None, dict]:
    proveedor = texto(data, "proveedor")
    err = validar_largo(proveedor, "proveedor", 120)
    if err:
        return err, {}
    notas = texto(data, "notas")
    err = validar_largo(notas, "notas", 300)
    if err:
        return err, {}

    items = data.get("items")
    if not isinstance(items, list) or not items:
        return "La compra debe incluir al menos un producto.", {}

    limpios = []
    vistos = set()
    for pos, item in enumerate(items, 1):
        if not isinstance(item, dict):
            return f"Ítem {pos}: formato inválido.", {}
        pid = item.get("producto_id")
        if not es_entero(pid) or pid <= 0:
            return f"Ítem {pos}: falta un 'producto_id' válido.", {}
        if int(pid) in vistos:
            return f"Ítem {pos}: el producto está repetido; suma las cantidades.", {}
        vistos.add(int(pid))
        cant = item.get("cantidad")
        if not es_entero(cant) or cant <= 0:
            return f"Ítem {pos}: 'cantidad' debe ser un entero mayor a 0.", {}
        costo = item.get("costo_unitario", 0)
        if not es_numero(costo) or costo < 0:
            return f"Ítem {pos}: 'costo_unitario' debe ser un número >= 0.", {}
        limpios.append({
            "producto_id": int(pid),
            "cantidad": int(cant),
            "costo_unitario": round(float(costo), 2),
        })

    return None, {"proveedor": proveedor, "notas": notas, "items": limpios}
