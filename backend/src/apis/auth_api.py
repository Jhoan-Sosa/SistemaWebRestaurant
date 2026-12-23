"""Endpoints de autenticación. Trasladado desde auth_rutas.py sin cambiar su
lógica de seguridad (CSRF, rate limiting, sesión HttpOnly/SameSite=Lax,
@login_requerido) ni sus respuestas.

  GET  /api/estado    → estado del sistema + token CSRF
  POST /api/setup     → primer usuario (sólo si no hay usuarios)
  POST /api/login     → iniciar sesión (403 a cuentas pendientes/inactivas,
                        sólo DESPUÉS de comprobar la contraseña)
  POST /api/registro  → crear cuenta desde el login
  GET  /api/roles     → roles que se pueden solicitar al registrarse
  POST /api/logout    → cerrar sesión
"""
import logging

from flask import Blueprint, jsonify, request, session

from src.apis.api_utilidades import json_body
from src.schemas.usuario_schema import (catalogo_roles, datos_login, nombre_rol,
                                        validar_registro, validar_setup)
from src.security.csrf import get_csrf_token
from src.security.dependencies import login_requerido
from src.security.rate_limit import (anotar_fallo_login, anotar_registro, bloqueado,
                                     limpiar_login, registro_bloqueado)
from src.services import usuarios_service
from src.services.usuarios_service import RegistroDuplicado

log = logging.getLogger(__name__)
auth_bp = Blueprint("auth", __name__)

MENSAJES_CUENTA_NO_ACTIVA = {
    "pendiente": ("CUENTA_PENDIENTE",
                  "Tu cuenta está pendiente de aprobación. Un administrador debe asignarte un rol."),
    "inactivo":  ("CUENTA_INACTIVA",
                  "Tu cuenta está desactivada. Contacta con un administrador."),
}


@auth_bp.route("/api/estado")
def estado():
    csrf = get_csrf_token()
    rol = session.get("rol")
    return jsonify({
        "tiene_usuarios": usuarios_service.hay_usuarios(),
        "autenticado":    "usuario_id" in session,
        "nombre":         session.get("nombre"),
        "rol":            rol,
        "rol_nombre":     nombre_rol(rol),
        "csrf_token":     csrf,
    })


@auth_bp.route("/api/setup", methods=["POST"])
def setup():
    if usuarios_service.hay_usuarios():
        return jsonify({"error": "El sistema ya está configurado."}), 403
    error, datos = validar_setup(request.get_json(silent=True) or {})
    if error:
        return jsonify({"error": error}), 422
    usuarios_service.crear_cuenta_inicial(datos)
    return jsonify({"ok": True, "mensaje": "Cuenta creada. Ya puedes iniciar sesión."})


@auth_bp.route("/api/login", methods=["POST"])
def login():
    ip = request.remote_addr or "?"
    if bloqueado(ip):
        return jsonify({"error": "Demasiados intentos fallidos. Espera unos minutos."}), 429
    datos = datos_login(request.get_json(silent=True) or {})
    fila = usuarios_service.verificar_credenciales(datos["usuario"], datos["password"])
    if fila is None:
        anotar_fallo_login(ip)
        return jsonify({"error": "Usuario o contraseña incorrectos."}), 401

    limpiar_login(ip)
    if fila["estado"] != "activo":
        # Sólo se revela el estado a quien demostró conocer la contraseña.
        code, mensaje = MENSAJES_CUENTA_NO_ACTIVA.get(
            fila["estado"], MENSAJES_CUENTA_NO_ACTIVA["inactivo"])
        return jsonify({"error": mensaje, "code": code}), 403
    session.clear()
    session.permanent = datos["recordar"]
    session["usuario_id"] = fila["id"]
    session["nombre"]     = fila["nombre"]
    session["rol"]        = fila["rol"]
    usuarios_service.registrar_acceso(fila["id"])
    csrf = get_csrf_token()
    return jsonify({"ok": True, "nombre": fila["nombre"], "rol": fila["rol"],
                    "rol_nombre": nombre_rol(fila["rol"]), "csrf_token": csrf})


@auth_bp.route("/api/registro", methods=["POST"])
def registro():
    ip = request.remote_addr or "?"
    if registro_bloqueado(ip):
        return jsonify({"error": "Demasiadas solicitudes de registro. Espera unos minutos."}), 429
    anotar_registro(ip)

    datos, errores = validar_registro(json_body())
    if errores:
        return jsonify({"error": "Revisa los campos marcados.", "campos": errores}), 422

    try:
        resultado = usuarios_service.registrar_cuenta(datos)
    except RegistroDuplicado as e:
        return jsonify({"error": "Algunos datos ya están registrados.", "campos": e.campos}), 409
    except Exception:
        log.exception("Error al registrar la cuenta.")
        return jsonify({"error": "No se pudo crear la cuenta. Inténtalo de nuevo."}), 500
    return jsonify(resultado), 201


@auth_bp.route("/api/roles")
def roles():
    return jsonify({"roles": catalogo_roles(solo_solicitables=True)})


@auth_bp.route("/api/logout", methods=["POST"])
@login_requerido
def logout():
    session.clear()
    return jsonify({"ok": True, "mensaje": "Sesión cerrada."})
