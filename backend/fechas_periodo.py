"""Fechas y períodos para finanzas (RF-09) y reportes (RF-10).

Responsabilidad: un único criterio de "día" para toda la app. Las fechas se
guardan como TIMESTAMPTZ (UTC en Neon); para agrupar por día se convierten a
la zona horaria del negocio (ZONA_HORARIA, por defecto America/Lima).

  - zona()              → zona horaria efectiva. Si el servidor PostgreSQL no
                          reconoce ZONA_HORARIA (instalaciones sin base de zonas),
                          usa ZONA_HORARIA_RESPALDO = '<-05>5' (UTC−5 fijo, sin
                          horario de verano, igual que Perú). Se resuelve una vez.
  - SQL_FECHA_LOCAL(col) → expresión SQL que convierte un TIMESTAMPTZ al día local
                          (usa el parámetro con nombre %(tz)s = zona()).
  - hoy_local(cur)      → fecha de hoy en la zona del negocio (la calcula PostgreSQL,
                          así no depende de tzdata en Windows).
  - leer_periodo(cur)   → lee ?desde= &hasta= (YYYY-MM-DD) con valores por defecto
                          (del 1.º del mes actual a hoy). Lanza ValueError si es inválido.
"""
import logging
import os
from datetime import date

from flask import request

from db import nueva_conexion
from validaciones_comunes import fecha_iso

log = logging.getLogger(__name__)

ZONA_HORARIA = os.environ.get("ZONA_HORARIA", "America/Lima")
ZONA_HORARIA_RESPALDO = os.environ.get("ZONA_HORARIA_RESPALDO", "<-05>5")
MAX_DIAS_PERIODO = 366 * 3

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
    """Parámetros con nombre para las consultas que usan SQL_FECHA_LOCAL."""
    return {"tz": zona(), "desde": desde, "hasta": hasta}


def leer_periodo(cur) -> tuple[date, date]:
    hoy = hoy_local(cur)
    crudo_desde, crudo_hasta = request.args.get("desde"), request.args.get("hasta")
    desde = fecha_iso(crudo_desde) if crudo_desde else hoy.replace(day=1)
    hasta = fecha_iso(crudo_hasta) if crudo_hasta else hoy
    if desde is None or hasta is None:
        raise ValueError("Las fechas deben tener el formato AAAA-MM-DD.")
    if desde > hasta:
        raise ValueError("La fecha 'desde' no puede ser posterior a 'hasta'.")
    if (hasta - desde).days > MAX_DIAS_PERIODO:
        raise ValueError("El período no puede superar los 3 años.")
    return desde, hasta
