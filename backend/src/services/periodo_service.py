"""Resolución del período de consulta de finanzas y reportes.

Combina el "hoy" del negocio (fechas_repository) con la validación de
periodo_schema. Trasladado desde fechas_periodo.leer_periodo, sin leer la
petición: la API le pasa los valores crudos de ?desde= &hasta=.
"""
from datetime import date

from src.repository.base_repository import cursor
from src.repository.fechas_repository import hoy_local
from src.schemas.periodo_schema import validar_periodo


def hoy() -> date:
    return hoy_local(cursor())


def resolver_periodo(crudo_desde: str | None, crudo_hasta: str | None) -> tuple[date, date]:
    """Lanza ValueError si el período es inválido."""
    return validar_periodo(crudo_desde, crudo_hasta, hoy())
