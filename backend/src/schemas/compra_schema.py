"""Constantes y validación de entrada de compras, órdenes de compra y recepciones.

Trasladado desde compras_validaciones.py (+ estados y condiciones de compras_modelo.py).
No accede a BD: las reglas que dependen de datos guardados viven en compras_service.
"""
from src.schemas.comun_schema import es_entero, es_numero, fecha_iso, texto, validar_largo
from src.schemas.venta_schema import METODOS_PAGO

ESTADOS_ORDEN = ("pendiente", "parcial", "recibida", "cancelada")
ESTADOS_ORDEN_ABIERTA = ("pendiente", "parcial")
CONDICIONES_PAGO = ("contado", "credito")


def _validar_items(items, costo_obligatorio: bool = True) -> tuple[str | None, list]:
    """Ítems [{producto_id, cantidad, costo_unitario}] sin productos repetidos."""
    if not isinstance(items, list) or not items:
        return "Debes incluir al menos un producto.", []
    limpios, vistos = [], set()
    for pos, item in enumerate(items, 1):
        if not isinstance(item, dict):
            return f"Ítem {pos}: formato inválido.", []
        pid = item.get("producto_id")
        if not es_entero(pid) or pid <= 0:
            return f"Ítem {pos}: falta un 'producto_id' válido.", []
        if int(pid) in vistos:
            return f"Ítem {pos}: el producto está repetido; suma las cantidades.", []
        vistos.add(int(pid))
        cant = item.get("cantidad")
        if not es_entero(cant) or cant <= 0:
            return f"Ítem {pos}: 'cantidad' debe ser un entero mayor a 0.", []
        limpio = {"producto_id": int(pid), "cantidad": int(cant)}
        costo = item.get("costo_unitario")
        if costo is None and not costo_obligatorio:
            limpio["costo_unitario"] = None
        else:
            costo = 0 if costo is None else costo
            if not es_numero(costo) or costo < 0:
                return f"Ítem {pos}: 'costo_unitario' debe ser un número >= 0.", []
            limpio["costo_unitario"] = round(float(costo), 2)
        limpios.append(limpio)
    return None, limpios


def _validar_pago(data: dict) -> tuple[str | None, dict]:
    """condicion_pago (contado/credito), metodo_pago (si contado) y fecha_vencimiento opcional."""
    condicion = texto(data, "condicion_pago") or "contado"
    if condicion not in CONDICIONES_PAGO:
        return "La condición de pago debe ser 'contado' o 'credito'.", {}
    metodo = texto(data, "metodo_pago") or None
    if metodo is not None and metodo not in METODOS_PAGO:
        return f"Método de pago inválido. Opciones: {', '.join(METODOS_PAGO)}.", {}
    vencimiento = None
    if data.get("fecha_vencimiento"):
        vencimiento = fecha_iso(data.get("fecha_vencimiento"))
        if vencimiento is None:
            return "'fecha_vencimiento' debe tener el formato AAAA-MM-DD.", {}
    return None, {"condicion_pago": condicion, "metodo_pago": metodo,
                  "fecha_vencimiento": vencimiento}


def _validar_notas(data: dict, maximo: int = 300) -> tuple[str | None, str]:
    notas = texto(data, "notas")
    return validar_largo(notas, "notas", maximo), notas


def _proveedor_id(data: dict, obligatorio: bool) -> tuple[str | None, int | None]:
    pid = data.get("proveedor_id")
    if pid in (None, "", 0):
        return ("Selecciona un proveedor." if obligatorio else None), None
    if not es_entero(pid) or pid <= 0:
        return "'proveedor_id' no es válido.", None
    return None, int(pid)


def validar_nueva_compra(data: dict) -> tuple[str | None, dict]:
    """Compra directa: {proveedor?, proveedor_id?, condicion_pago?, metodo_pago?,
    fecha_vencimiento?, notas?, items:[…]}."""
    proveedor = texto(data, "proveedor")
    err = validar_largo(proveedor, "proveedor", 120)
    if err:
        return err, {}
    err, proveedor_id = _proveedor_id(data, obligatorio=False)
    if err:
        return err, {}
    err, notas = _validar_notas(data)
    if err:
        return err, {}
    err, pago = _validar_pago(data)
    if err:
        return err, {}
    if pago["condicion_pago"] == "credito" and proveedor_id is None:
        return "Para comprar a crédito debes seleccionar un proveedor registrado.", {}
    err, items = _validar_items(data.get("items"))
    if err:
        return ("La compra debe incluir al menos un producto." if not data.get("items") else err), {}
    return None, {"proveedor": proveedor, "proveedor_id": proveedor_id, "notas": notas,
                  "items": items, **pago}


def validar_orden(data: dict) -> tuple[str | None, dict]:
    """Orden de compra: {proveedor_id, fecha_entrega?, condicion_pago?, notas?, items:[…]}."""
    err, proveedor_id = _proveedor_id(data, obligatorio=True)
    if err:
        return err, {}
    fecha_entrega = None
    if data.get("fecha_entrega"):
        fecha_entrega = fecha_iso(data.get("fecha_entrega"))
        if fecha_entrega is None:
            return "'fecha_entrega' debe tener el formato AAAA-MM-DD.", {}
    condicion = texto(data, "condicion_pago") or "contado"
    if condicion not in CONDICIONES_PAGO:
        return "La condición de pago debe ser 'contado' o 'credito'.", {}
    err, notas = _validar_notas(data)
    if err:
        return err, {}
    err, items = _validar_items(data.get("items"))
    if err:
        return err, {}
    return None, {"proveedor_id": proveedor_id, "fecha_entrega": fecha_entrega,
                  "condicion_pago": condicion, "notas": notas, "items": items}


def validar_recepcion(data: dict) -> tuple[str | None, dict]:
    """Recepción: {items:[{producto_id, cantidad, costo_unitario?}], metodo_pago?,
    fecha_vencimiento?, notas?}. Sin costo se usa el de la orden."""
    err, items = _validar_items(data.get("items"), costo_obligatorio=False)
    if err:
        return err, {}
    err, notas = _validar_notas(data)
    if err:
        return err, {}
    err, pago = _validar_pago({**data, "condicion_pago": "contado"})
    if err:
        return err, {}
    return None, {"items": items, "notas": notas, "metodo_pago": pago["metodo_pago"],
                  "fecha_vencimiento": pago["fecha_vencimiento"]}


def validar_cancelacion(data: dict) -> tuple[str | None, str]:
    motivo = texto(data, "motivo")
    err = validar_largo(motivo, "motivo", 200, obligatorio=True)
    return err, motivo
