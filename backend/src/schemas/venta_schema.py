"""Esquema y validación de entrada de ventas (RF-05).

Responsabilidad:
  - Métodos de pago aceptados y sus etiquetas (antes ventas_metodo_pago.py).
    Otros módulos los importan desde aquí: clientes, compras, finanzas, reportes.
  - validar_nueva_venta → comprueba tipos, rangos y campos requeridos del
    cuerpo de POST /api/ventas (antes ventas_validaciones.py).
  - validar_datos_cliente_venta → campos opcionales de cliente de la venta
    (RF-07: cliente_id, condicion_pago, monto_inicial; antes clientes_ventas.py).
    Reglas: sin cliente_id la venta es anónima y al contado; 'credito' exige
    cliente_id; monto_inicial sólo en crédito.
No accede a la BD.
"""
from src.schemas.comun_schema import es_entero, es_numero

# ---- métodos de pago ---------------------------------------------------

METODOS_PAGO: tuple[str, ...] = (
    "efectivo",
    "tarjeta",
    "transferencia",
    "yape",
    "plin",
)

_ETIQUETAS: dict[str, str] = {
    "efectivo":      "Efectivo",
    "tarjeta":       "Tarjeta",
    "transferencia": "Transferencia bancaria",
    "yape":          "Yape",
    "plin":          "Plin",
}


def es_valido(metodo: str) -> bool:
    return metodo in METODOS_PAGO


def etiqueta(metodo: str) -> str:
    return _ETIQUETAS.get(metodo, metodo)


CONDICIONES_PAGO = ("contado", "credito")


def validar_datos_cliente_venta(data: dict) -> str | None:
    cliente_id = data.get("cliente_id")
    condicion = data.get("condicion_pago", "contado") or "contado"
    if cliente_id is not None and (not es_entero(cliente_id) or cliente_id <= 0):
        return "'cliente_id' no es válido."
    if condicion not in CONDICIONES_PAGO:
        return "La condición de pago debe ser 'contado' o 'credito'."
    if condicion == "credito" and cliente_id is None:
        return "Para vender a crédito debes seleccionar un cliente."
    monto_inicial = data.get("monto_inicial", 0) or 0
    if not es_numero(monto_inicial) or monto_inicial < 0:
        return "El pago inicial debe ser un número >= 0."
    if condicion == "contado" and monto_inicial:
        return "El pago inicial sólo aplica a ventas a crédito."
    return None


# ---- validación de una nueva venta -------------------------------------

def validar_nueva_venta(data: dict) -> str | None:
    """
    Valida los datos para crear una venta.
    Retorna un mensaje de error (str) o None si todo es válido.
    """
    metodo = data.get("metodo_pago", "")
    if not metodo:
        return "El campo 'metodo_pago' es obligatorio."
    if metodo not in METODOS_PAGO:
        return f"Método de pago inválido. Opciones: {', '.join(METODOS_PAGO)}."

    items = data.get("items")
    if not isinstance(items, list) or not items:
        return "La venta debe incluir al menos un producto."

    desc = data.get("descuento", 0)
    if not isinstance(desc, (int, float)) or desc < 0:
        return "El descuento global debe ser un número >= 0."

    for i, item in enumerate(items, 1):
        err = _validar_item(item, i)
        if err:
            return err

    # Campos opcionales de RF-07: cliente_id, condicion_pago, monto_inicial
    return validar_datos_cliente_venta(data)


def _validar_item(item: dict, pos: int) -> str | None:
    if not item.get("producto_id"):
        return f"Item {pos}: falta 'producto_id'."

    cant = item.get("cantidad")
    if not isinstance(cant, (int, float)) or cant <= 0:
        return f"Item {pos}: 'cantidad' debe ser mayor a 0."

    precio = item.get("precio_unitario")
    if precio is None or not isinstance(precio, (int, float)) or precio < 0:
        return f"Item {pos}: 'precio_unitario' debe ser un número >= 0."

    desc = item.get("descuento_item", 0)
    if not isinstance(desc, (int, float)) or desc < 0:
        return f"Item {pos}: 'descuento_item' debe ser un número >= 0."

    return None
