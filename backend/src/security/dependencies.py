"""Dependencias de acceso para los endpoints (equivalente Flask de las
dependencies de FastAPI en HaruNikkeiApp_Backend).

Responsabilidad: decoradores que se ejecutan antes de la vista.
  login_requerido → 401 si no hay sesión activa (trasladado sin cambios desde auth.py).
  rol_requerido   → exige sesión, cuenta activa y uno de los roles indicados
                    (trasladado desde auth_roles.py). Lee el rol de la BD en cada
                    petición: un cambio de rol o una desactivación aplica de
                    inmediato aunque la sesión ya exista.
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


def rol_requerido(*roles: str):
    """Exige sesión, cuenta activa y uno de `roles` (403 si no se cumple)."""
    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            # Import diferido: security no depende de services al importar el paquete.
            from src.services.usuarios_service import rol_de_usuario

            if "usuario_id" not in session:
                return jsonify({"error": "No autenticado.", "code": "UNAUTHENTICATED"}), 401
            info = rol_de_usuario(session["usuario_id"])
            if not info or info["estado"] != "activo" or info["rol"] not in roles:
                return jsonify({"error": "No tienes permiso para realizar esta acción.",
                                "code": "FORBIDDEN"}), 403
            return vista(*args, **kwargs)
        return envoltura
    return decorador
