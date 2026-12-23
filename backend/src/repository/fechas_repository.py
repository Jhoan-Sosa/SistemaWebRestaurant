"""Fechas en la BD: zona horaria del negocio y "día local" (trasladado desde fechas_periodo.py).

Un único criterio de "día" para toda la app. Las fechas se guardan como
TIMESTAMPTZ (UTC en Neon); para agrupar por día se convierten a la zona del
negocio (ZONA_HORARIA, por defecto America/Lima).

  zona()                → zona efectiva. Si PostgreSQL no reconoce ZONA_HORARIA
                          (instalaciones sin base de zonas) usa ZONA_HORARIA_RESPALDO
                          = '<-05>5' (UTC−5 fijo, igual que Perú). Se resuelve una vez.
  SQL_FECHA_LOCAL(col)  → expresión SQL: TIMESTAMPTZ → día local (usa %(tz)s = zona()).
  hoy_local(cur)        → fecha de hoy en la zona del negocio (la calcula PostgreSQL,
                          así no depende de tzdata en Windows).
  parametros_periodo()  → parámetros con nombre (tz, desde, hasta) para esas consultas.
"""
import logging
import os
from datetime import date

from src.repository.base_repository import nueva_conexion

log = logging.getLogger(__name__)

ZONA_HORARIA = os.environ.get("ZONA_HORARIA", "America/Lima")
ZONA_HORARIA_RESPALDO = os.environ.get("ZONA_HORARIA_RESPALDO", "<-05>5")

_zona_resuelta: str | None = None


def zona() -> str:
    """Zona horaria que acepta el servidor (se comprueba con una conexión aparte,
    para no abortar la transacción del request si el nombre no existe)."""
    global _zona_resuelta
    if _zona_resuelta is None:
        conn = nueva_conexion()
        try:
            conn.cursor().execute("SELECT NOW() AT TIME ZONE %s", (ZONA_HORARIA,))
            _zona_resuelta = ZONA_HORARIA
        except Exception:
            log.warning("PostgreSQL no reconoce la zona '%s'; se usa '%s'.",
                        ZONA_HORARIA, ZONA_HORARIA_RESPALDO)
            _zona_resuelta = ZONA_HORARIA_RESPALDO
        finally:
            conn.close()
    return _zona_resuelta


def SQL_FECHA_LOCAL(columna: str) -> str:
    return f"(({columna}) AT TIME ZONE %(tz)s)::date"


def hoy_local(cur) -> date:
    cur.execute("SELECT (NOW() AT TIME ZONE %s)::date AS hoy", (zona(),))
    return cur.fetchone()["hoy"]


def parametros_periodo(desde: date, hasta: date) -> dict:
    return {"tz": zona(), "desde": desde, "hasta": hasta}
