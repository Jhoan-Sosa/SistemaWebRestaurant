"""Decoradores de autenticación y autorización.

Responsabilidad: proteger endpoints que requieren sesión activa.
"""
from functools import wraps

from flask import jsonify, session


def login_requerido(vista):
    """Rechaza la petición con 401 si no hay sesión de usuario activa."""
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if "usuario_id" not in session:
            return jsonify({"error": "No autenticado.", "code": "UNAUTHENTICATED"}), 401
        return vista(*args, **kwargs)
    return envoltura
