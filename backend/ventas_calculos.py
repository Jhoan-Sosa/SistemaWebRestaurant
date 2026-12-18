"""Cálculo de totales y descuentos para RF-05.

Responsabilidad: aritmética financiera precisa con Decimal para evitar
errores de punto flotante en los totales de ventas.

Notas fiscales (Perú):
  - Los precios en 'productos' ya incluyen IGV (precio con impuesto incluido).
  - El campo 'impuesto' en ventas queda en 0.00 por defecto.
  - Para desglosar IGV en el futuro: impuesto = total * 18 / 118
"""
from decimal import ROUND_HALF_UP, Decimal


def calcular_subtotal_item(
    precio_unitario: float,
    cantidad: int,
    descuento_item: float = 0.0,
) -> float:
    """Subtotal de un ítem = precio × cantidad − descuento_item. Mínimo 0."""
    precio  = Decimal(str(precio_unitario))
    cant    = Decimal(str(cantidad))
    desc    = Decimal(str(descuento_item))
    result  = (precio * cant) - desc
    result  = max(result, Decimal("0"))
    return float(result.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calcular_totales(
    items: list[dict],
    descuento_global: float = 0.0,
) -> dict[str, float]:
    """
    Recibe lista de items con claves: precio_unitario, cantidad, descuento_item.
    Devuelve dict con subtotal, descuento, impuesto, total.
    """
    subtotal = Decimal("0.00")
    for item in items:
        subtotal += Decimal(str(
            calcular_subtotal_item(
                item["precio_unitario"],
                item["cantidad"],
                item.get("descuento_item", 0.0),
            )
        ))

    desc  = Decimal(str(descuento_global)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    base  = max(subtotal - desc, Decimal("0"))

    return {
        "subtotal":  float(subtotal),
        "descuento": float(desc),
        "impuesto":  0.0,   # IGV incluido en precio; desglosar cuando se requiera
        "total":     float(base),
    }
