"""Validaciones de entrada para RF-05: Registro y gestión de ventas.

Responsabilidad: verificar que los datos enviados por el cliente sean correctos
antes de pasarlos a la lógica de negocio o a la base de datos.
No hace consultas a BD; sólo valida tipos, rangos y campos requeridos.
"""
from ventas_metodo_pago import METODOS_PAGO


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

    return None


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


def validar_nuevo_producto(data: dict) -> str | None:
    """Valida los datos para crear un producto en el catálogo."""
    if not data.get("codigo", "").strip():
        return "El campo 'codigo' es obligatorio."
    if not data.get("nombre", "").strip():
        return "El campo 'nombre' es obligatorio."

    precio = data.get("precio_unitario")
    if precio is None or not isinstance(precio, (int, float)) or precio < 0:
        return "'precio_unitario' debe ser un número >= 0."

    stock = data.get("stock", 0)
    if not isinstance(stock, (int, float)) or stock < 0:
        return "'stock' debe ser un número entero >= 0."

    return None
