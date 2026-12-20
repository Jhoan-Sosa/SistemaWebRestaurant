"""Serialización de filas de BD a JSON (requerimiento no funcional transversal).

Responsabilidad: convertir los tipos que devuelve psycopg2 (Decimal, datetime,
date) a tipos que jsonify acepta. Lo usan todos los módulos *_consulta.py para
no duplicar esta lógica.
"""
from datetime import date, datetime
from decimal import Decimal


def serializar_valor(val):
    """Convierte un valor individual a un tipo serializable por json.dumps."""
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
