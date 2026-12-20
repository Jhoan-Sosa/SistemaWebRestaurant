"""Utilidades compartidas por los blueprints REST (requerimiento no funcional).

Responsabilidad:
  - ejecutar_operacion → ejecuta una operación de escritura y traduce las
    excepciones de negocio a respuestas JSON, haciendo rollback ante error:
        ValueError  → 422 (dato inválido / regla de negocio)
        LookupError → 404 (recurso inexistente)
        Exception   → 500 (error interno, sin filtrar detalles al cliente)
  - entero_query / booleano_query → lectura segura de parámetros ?query.
"""
import logging

from flask import jsonify, request

log = logging.getLogger(__name__)


def ejecutar_operacion(db, operacion, codigo_ok: int = 200, mensaje_500: str = "Error interno."):
    try:
        resultado = operacion()
        return jsonify(resultado), codigo_ok
    except LookupError as e:
        db.rollback()
        return jsonify({"error": str(e)}), 404
    except ValueError as e:
        db.rollback()
        return jsonify({"error": str(e)}), 422
    except Exception:
        db.rollback()
        log.exception(mensaje_500)
        return jsonify({"error": mensaje_500}), 500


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


def json_body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}
