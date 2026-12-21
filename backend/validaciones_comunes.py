"""Validadores primitivos reutilizables (requerimiento no funcional: integridad de datos).

Responsabilidad: comprobaciones de tipo y formato que comparten las
validaciones de productos, inventario, compras, clientes, proveedores y
finanzas. No accede a BD.
"""
import re
from datetime import date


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


# ---- contacto y documentos (compartido por clientes y proveedores) ----
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
RE_TELEFONO = re.compile(r"^\+?[0-9 ()-]{6,20}$")
RE_RUC = re.compile(r"^(10|15|16|17|20)\d{9}$")
MENSAJE_RUC = "El RUC debe tener 11 dígitos y empezar con 10, 15, 16, 17 o 20."


def validar_contacto(telefono: str, email: str, obligatorio: bool = True) -> str | None:
    """Teléfono y email con formato válido; si obligatorio, al menos uno de los dos."""
    if obligatorio and not telefono and not email:
        return "Registra al menos un dato de contacto: teléfono o email."
    if telefono and not RE_TELEFONO.match(telefono):
        return "El teléfono debe tener entre 6 y 20 dígitos (se permite +, espacios y guiones)."
    if email and (len(email) > 120 or not RE_EMAIL.match(email)):
        return "El email no tiene un formato válido."
    return None


def fecha_iso(valor) -> date | None:
    """Convierte 'YYYY-MM-DD' en date; None si falta o es inválida."""
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        return date.fromisoformat(valor.strip()[:10])
    except ValueError:
        return None
