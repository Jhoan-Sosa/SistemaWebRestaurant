"""Validaciones de entrada para movimientos manuales y umbral de stock bajo.

Responsabilidad: validar tipo, cantidad y motivo de un movimiento manual y el
valor del umbral global. No accede a BD.
"""
from inventario_movimientos import MOTIVOS_MANUALES, TIPOS
from validaciones_comunes import es_entero, texto, validar_largo

CANTIDAD_MAXIMA = 1_000_000


def validar_movimiento_manual(data: dict) -> tuple[str | None, dict]:
    producto_id = data.get("producto_id")
    if not es_entero(producto_id) or producto_id <= 0:
        return "Debes indicar un 'producto_id' válido.", {}

    tipo = texto(data, "tipo")
    if tipo not in TIPOS:
        return f"Tipo de movimiento inválido. Opciones: {', '.join(TIPOS)}.", {}

    cantidad = data.get("cantidad")
    if not es_entero(cantidad) or cantidad <= 0 or cantidad > CANTIDAD_MAXIMA:
        return "La cantidad debe ser un entero mayor a 0.", {}

    motivo = texto(data, "motivo") or "ajuste_manual"
    if motivo not in MOTIVOS_MANUALES:
        return f"Motivo inválido. Opciones: {', '.join(MOTIVOS_MANUALES)}.", {}

    notas = texto(data, "notas")
    err = validar_largo(notas, "notas", 300)
    if err:
        return err, {}

    return None, {
        "producto_id": int(producto_id),
        "tipo": tipo,
        "cantidad": int(cantidad),
        "motivo": motivo,
        "notas": notas,
    }


def validar_umbral(valor) -> str | None:
    if not es_entero(valor) or valor < 0 or valor > CANTIDAD_MAXIMA:
        return "El umbral debe ser un entero mayor o igual a 0."
    return None
