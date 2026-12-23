"""Constantes y validación de entrada del inventario (kardex y alertas).

Trasladado desde inventario_validaciones.py, más las constantes de
inventario_movimientos.py (tipos y motivos) e inventario_modelo.py (umbral por defecto).
No accede a BD.
"""
from src.schemas.comun_schema import es_entero, texto, validar_largo

UMBRAL_STOCK_BAJO_DEFECTO = 5
CANTIDAD_MAXIMA = 1_000_000

TIPOS = ("entrada", "salida")

# Motivos automáticos (los genera el sistema) y manuales (los elige el usuario)
MOTIVO_STOCK_INICIAL = "stock_inicial"
MOTIVO_VENTA = "venta"
MOTIVO_ANULACION_VENTA = "anulacion_venta"
MOTIVO_COMPRA = "compra"
MOTIVO_AJUSTE = "ajuste_manual"

MOTIVOS_MANUALES = (MOTIVO_AJUSTE, "merma", "consumo_interno", "devolucion")
MOTIVOS = (MOTIVO_STOCK_INICIAL, MOTIVO_VENTA, MOTIVO_ANULACION_VENTA,
           MOTIVO_COMPRA, *MOTIVOS_MANUALES)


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
