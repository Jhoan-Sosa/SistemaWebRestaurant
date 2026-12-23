"""Validación de períodos ?desde= &hasta= (trasladado desde fechas_periodo.leer_periodo).

Valores por defecto: del 1.º del mes de `hoy` a `hoy`. Lanza ValueError si el
formato o el rango no son válidos. No accede a BD (recibe `hoy` ya calculado).
"""
from datetime import date

from src.schemas.comun_schema import fecha_iso

MAX_DIAS_PERIODO = 366 * 3


def validar_periodo(crudo_desde: str | None, crudo_hasta: str | None,
                    hoy: date) -> tuple[date, date]:
    desde = fecha_iso(crudo_desde) if crudo_desde else hoy.replace(day=1)
    hasta = fecha_iso(crudo_hasta) if crudo_hasta else hoy
    if desde is None or hasta is None:
        raise ValueError("Las fechas deben tener el formato AAAA-MM-DD.")
    if desde > hasta:
        raise ValueError("La fecha 'desde' no puede ser posterior a 'hasta'.")
    if (hasta - desde).days > MAX_DIAS_PERIODO:
        raise ValueError("El período no puede superar los 3 años.")
    return desde, hasta
