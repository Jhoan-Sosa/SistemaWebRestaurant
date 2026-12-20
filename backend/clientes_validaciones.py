"""Validaciones de datos de contacto para RF-07: Gestión de clientes.

Responsabilidad: validar nombre, documento (DNI/RUC/CE/Pasaporte), teléfono,
email y dirección; y los datos de un pago/abono. No accede a BD.

Regla de contacto obligatorio: el cliente debe tener nombre y al menos un
medio de contacto (teléfono o email).
"""
import re

from validaciones_comunes import es_entero, es_numero, texto, validar_largo
from ventas_metodo_pago import METODOS_PAGO

TIPOS_DOCUMENTO = ("NINGUNO", "DNI", "RUC", "CE", "PASAPORTE")

_RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_RE_TELEFONO = re.compile(r"^\+?[0-9 ()-]{6,20}$")
_FORMATO_DOCUMENTO = {
    "DNI": (re.compile(r"^\d{8}$"), "El DNI debe tener 8 dígitos."),
    "RUC": (re.compile(r"^(10|15|16|17|20)\d{9}$"), "El RUC debe tener 11 dígitos y empezar con 10, 15, 16, 17 o 20."),
    "CE": (re.compile(r"^[A-Za-z0-9]{6,12}$"), "El carné de extranjería debe tener 6 a 12 caracteres alfanuméricos."),
    "PASAPORTE": (re.compile(r"^[A-Za-z0-9]{6,12}$"), "El pasaporte debe tener 6 a 12 caracteres alfanuméricos."),
}

CAMPOS_CLIENTE = ("nombre", "tipo_documento", "numero_documento",
                  "telefono", "email", "direccion", "notas")


def validar_cliente(data: dict, actual: dict | None = None) -> tuple[str | None, dict]:
    """
    Valida los datos de un cliente.
    actual=None → creación. actual=dict → edición: los campos ausentes se
    toman del registro actual para validar el resultado final completo.
    """
    base = dict(actual or {})
    for campo in CAMPOS_CLIENTE:
        if campo in data:
            base[campo] = data[campo]

    nombre = texto(base, "nombre")
    err = validar_largo(nombre, "nombre", 120, obligatorio=True)
    if err:
        return err, {}

    tipo_doc = (texto(base, "tipo_documento") or "NINGUNO").upper()
    if tipo_doc not in TIPOS_DOCUMENTO:
        return f"Tipo de documento inválido. Opciones: {', '.join(TIPOS_DOCUMENTO)}.", {}
    numero_doc = texto(base, "numero_documento").upper()
    if tipo_doc == "NINGUNO":
        numero_doc = ""
    else:
        if not numero_doc:
            return "Ingresa el número de documento o elige 'NINGUNO'.", {}
        patron, mensaje = _FORMATO_DOCUMENTO[tipo_doc]
        if not patron.match(numero_doc):
            return mensaje, {}

    telefono = texto(base, "telefono")
    email = texto(base, "email").lower()
    if not telefono and not email:
        return "Registra al menos un dato de contacto: teléfono o email.", {}
    if telefono and not _RE_TELEFONO.match(telefono):
        return "El teléfono debe tener entre 6 y 20 dígitos (se permite +, espacios y guiones).", {}
    if email and (len(email) > 120 or not _RE_EMAIL.match(email)):
        return "El email no tiene un formato válido.", {}

    direccion = texto(base, "direccion")
    err = validar_largo(direccion, "direccion", 200)
    if err:
        return err, {}
    notas = texto(base, "notas")
    err = validar_largo(notas, "notas", 300)
    if err:
        return err, {}

    return None, {
        "nombre": nombre,
        "tipo_documento": tipo_doc,
        "numero_documento": numero_doc,
        "telefono": telefono,
        "email": email,
        "direccion": direccion,
        "notas": notas,
    }


def validar_pago(data: dict) -> tuple[str | None, dict]:
    """Valida un abono: monto > 0, método de pago válido, venta opcional."""
    monto = data.get("monto")
    if not es_numero(monto) or monto <= 0:
        return "El monto debe ser un número mayor a 0.", {}
    metodo = texto(data, "metodo_pago")
    if metodo not in METODOS_PAGO:
        return f"Método de pago inválido. Opciones: {', '.join(METODOS_PAGO)}.", {}
    venta_id = data.get("venta_id")
    if venta_id is not None and (not es_entero(venta_id) or venta_id <= 0):
        return "'venta_id' no es válido.", {}
    notas = texto(data, "notas")
    err = validar_largo(notas, "notas", 300)
    if err:
        return err, {}
    return None, {
        "monto": round(float(monto), 2),
        "metodo_pago": metodo,
        "venta_id": int(venta_id) if venta_id is not None else None,
        "notas": notas,
    }
