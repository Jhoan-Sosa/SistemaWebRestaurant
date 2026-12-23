"""Base común de los repositorios (sustituye al firestore_repository de Haru).

Responsabilidad: conexión a la BD, transacciones y conversión de filas a JSON.
Es el único módulo que conoce el driver (psycopg2). BD actual: PostgreSQL
(Neon) vía DATABASE_URL_UNPOOLED / DATABASE_URL.

Contenido trasladado desde:
  db.py                  → get_db, nueva_conexion, cerrar_conexion (flask.g por request)
  serializacion_json.py  → serializar_valor, fila_a_dict, filas_a_lista

  get_db()          → conexión de la petición (se crea una vez y se guarda en flask.g).
  cerrar_conexion() → la cierra; main.py la registra en teardown_appcontext.
  nueva_conexion()  → conexión directa con autocommit para DDL (init/migraciones).
  cursor()          → cursor de la conexión de la petición (lecturas).
  transaccion()     → context manager: entrega un cursor, COMMIT si el bloque
                      termina bien y ROLLBACK ante cualquier excepción (se re-lanza).
  ErrorDuplicado    → excepción de violación de índice único; los servicios la
                      capturan para devolver un mensaje claro sin importar psycopg2.
"""
import os
import urllib.parse
from contextlib import contextmanager
from datetime import date, datetime
from decimal import Decimal

import psycopg2
import psycopg2.errors
import psycopg2.extras
from flask import g

ErrorDuplicado = psycopg2.errors.UniqueViolation


# ---- conexión -----------------------------------------------------------

def _clean_url(url: str) -> str:
    """Elimina parámetros que psycopg2 no reconoce (ej. channel_binding)."""
    p = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qs(p.query)
    safe = {k: v[0] for k, v in q.items() if k in ("sslmode", "connect_timeout", "options")}
    return urllib.parse.urlunparse(p._replace(query=urllib.parse.urlencode(safe)))


def _url() -> str:
    return os.environ.get("DATABASE_URL_UNPOOLED") or os.environ.get("DATABASE_URL", "")


def get_db() -> psycopg2.extensions.connection:
    """Conexión de request: se crea una vez por solicitud y se guarda en flask.g."""
    if "db" not in g:
        g.db = psycopg2.connect(
            _clean_url(_url()),
            cursor_factory=psycopg2.extras.RealDictCursor,
        )
        g.db.autocommit = False
    return g.db


def cerrar_conexion(_exc=None) -> None:
    """teardown_appcontext: cierra la conexión del request (sin commit = rollback)."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def nueva_conexion() -> psycopg2.extensions.connection:
    """Conexión directa con autocommit=True para DDL (init_db, migraciones)."""
    conn = psycopg2.connect(_clean_url(_url()))
    conn.autocommit = True
    return conn


def cursor():
    return get_db().cursor()


@contextmanager
def transaccion():
    db = get_db()
    try:
        yield db.cursor()
        db.commit()
    except Exception:
        db.rollback()
        raise


# ---- filas → JSON -------------------------------------------------------

def serializar_valor(val):
    """Convierte Decimal / datetime / date a tipos que jsonify acepta."""
    if isinstance(val, (datetime, date)):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


def fila_a_dict(row) -> dict:
    """Convierte una fila (RealDictRow) en dict serializable."""
    return {k: serializar_valor(v) for k, v in dict(row).items()}


def filas_a_lista(rows) -> list[dict]:
    return [fila_a_dict(r) for r in rows]
