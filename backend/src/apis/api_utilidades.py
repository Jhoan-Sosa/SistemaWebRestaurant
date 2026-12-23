"""Lectura segura de la petición HTTP, compartida por todas las APIs.

Trasladado desde rutas_utilidades.py (la parte de ejecutar_operacion pasó a
security/errors.responder, ya sin necesidad de recibir la conexión).

  entero_query / booleano_query → parámetros ?query con valores por defecto y límites.
  texto_query                   → parámetro ?query de texto recortado (None si vacío).
  json_body                     → cuerpo JSON como dict ({} si falta o no es objeto).
  periodo_query                 → ?desde= &hasta= resueltos por periodo_service
                                  (lanza ValueError si son inválidos).
"""
from flask import request

from src.services.periodo_service import resolver_periodo


def periodo_query():
    return resolver_periodo(request.args.get("desde"), request.args.get("hasta"))


def entero_query(nombre: str, defecto: int | None = None, minimo: int = 0,
                 maximo: int | None = None) -> int | None:
    valor = request.args.get(nombre)
    if valor is None or valor == "":
        return defecto
    try:
        n = int(valor)
    except ValueError:
        return defecto
    n = max(n, minimo)
    return min(n, maximo) if maximo is not None else n


def booleano_query(nombre: str) -> bool:
    return request.args.get(nombre, "").lower() in ("1", "true", "si", "sí")


def texto_query(nombre: str) -> str | None:
    return (request.args.get(nombre) or "").strip() or None


def json_body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}
