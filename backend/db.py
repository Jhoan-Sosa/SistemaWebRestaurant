"""Gestión de la conexión a PostgreSQL.

Responsabilidad: proveer get_db() (conexión ligada a flask.g por request)
y nueva_conexion() (conexión directa para init/migraciones fuera de request).
"""
import os
import urllib.parse

import psycopg2
import psycopg2.extras
from flask import g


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


def nueva_conexion() -> psycopg2.extensions.connection:
    """Conexión directa con autocommit=True para DDL (init_db, migraciones)."""
    conn = psycopg2.connect(_clean_url(_url()))
    conn.autocommit = True
    return conn
