"""Validadores primitivos reutilizables (requerimiento no funcional: integridad de datos).

Responsabilidad: comprobaciones de tipo y formato que comparten las
validaciones de productos, inventario, compras y clientes. No accede a BD.
"""


def es_numero(valor) -> bool:
    """True si es int/float real (excluye bool, que en Python es subclase de int)."""
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


def es_entero(valor) -> bool:
    """True si es un entero (acepta 5.0 pero no 5.5 ni bool)."""
    if not es_numero(valor):
        return False
    return float(valor).is_integer()


def texto(data: dict, campo: str) -> str:
    """Obtiene un campo de texto recortado; '' si falta o no es str."""
    valor = data.get(campo, "")
    return valor.strip() if isinstance(valor, str) else ""


def validar_largo(valor: str, campo: str, maximo: int, obligatorio: bool = False) -> str | None:
    if obligatorio and not valor:
        return f"El campo '{campo}' es obligatorio."
    if len(valor) > maximo:
        return f"El campo '{campo}' no puede superar {maximo} caracteres."
    return None
