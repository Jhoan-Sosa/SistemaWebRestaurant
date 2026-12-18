"""Métodos de pago aceptados en RF-05.

Responsabilidad: centralizar las constantes y etiquetas de métodos de pago
para que validaciones, registros y la API los usen desde un único lugar.
"""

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
