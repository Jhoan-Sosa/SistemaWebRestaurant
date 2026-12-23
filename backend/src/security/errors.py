"""Traducción uniforme de errores de negocio a respuestas HTTP JSON.

Responsabilidad: que las APIs no repitan try/except. El rollback ya lo hizo
la capa de repositorio (base_repository.transaccion), así que aquí solo se
decide el código HTTP y el mensaje:

    ValueError  → 422 (dato inválido o regla de negocio incumplida)
    LookupError → 404 (recurso inexistente)
    Exception   → 500 (error interno; se registra en el log y no se filtran detalles)
"""
import logging

from flask import jsonify

log = logging.getLogger(__name__)


def responder(operacion, codigo_ok: int = 200, mensaje_500: str = "Error interno."):
    """Ejecuta `operacion()` y devuelve (json, código) según el resultado o la excepción."""
    try:
        return jsonify(operacion()), codigo_ok
    except LookupError as e:
        return jsonify({"error": str(e)}), 404
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    except Exception:
        log.exception(mensaje_500)
        return jsonify({"error": mensaje_500}), 500
