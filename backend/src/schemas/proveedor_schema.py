"""Validación de datos de proveedores (trasladado desde proveedores_validaciones.py).

Valida razón social, RUC, contacto, teléfono/email, dirección y días de
crédito. Reutiliza los validadores de contacto/RUC de comun_schema (los mismos
que usan los clientes). No accede a BD.
"""
from src.schemas.comun_schema import (MENSAJE_RUC, RE_RUC, es_entero, texto,
                                      validar_contacto, validar_largo)

CAMPOS_PROVEEDOR = ("razon_social", "ruc", "contacto", "telefono", "email",
                    "direccion", "dias_credito", "notas")


def validar_proveedor(data: dict, actual: dict | None = None) -> tuple[str | None, dict]:
    """actual=None → alta; actual=dict → edición (valida el estado final combinado)."""
    base = dict(actual or {})
    for campo in CAMPOS_PROVEEDOR:
        if campo in data:
            base[campo] = data[campo]

    razon = texto(base, "razon_social")
    err = validar_largo(razon, "razon_social", 150, obligatorio=True)
    if err:
        return err, {}

    ruc = texto(base, "ruc")
    if ruc and not RE_RUC.match(ruc):
        return MENSAJE_RUC, {}

    contacto = texto(base, "contacto")
    err = validar_largo(contacto, "contacto", 120)
    if err:
        return err, {}

    telefono = texto(base, "telefono")
    email = texto(base, "email").lower()
    err = validar_contacto(telefono, email)
    if err:
        return err, {}

    direccion = texto(base, "direccion")
    err = validar_largo(direccion, "direccion", 200)
    if err:
        return err, {}

    dias = base.get("dias_credito", 0)
    if dias in (None, ""):
        dias = 0
    if not es_entero(dias) or not 0 <= dias <= 365:
        return "'dias_credito' debe ser un entero entre 0 y 365.", {}

    notas = texto(base, "notas")
    err = validar_largo(notas, "notas", 300)
    if err:
        return err, {}

    return None, {
        "razon_social": razon, "ruc": ruc, "contacto": contacto,
        "telefono": telefono, "email": email, "direccion": direccion,
        "dias_credito": int(dias), "notas": notas,
    }
