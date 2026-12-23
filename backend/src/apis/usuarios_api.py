"""Endpoints de gestión de usuarios y roles (sólo Administrador).
Trasladado desde usuarios_rutas.py; la lógica está en services/usuarios_service.py.

  GET /api/usuarios                → listar (?estado=pendiente|activo|inactivo)
  GET /api/usuarios/roles          → catálogo completo de roles
  PUT /api/usuarios/<id>/rol       → {rol}    asigna rol y activa la cuenta
  PUT /api/usuarios/<id>/estado    → {estado} 'activo' | 'inactivo'
"""
from flask import Blueprint, jsonify, request, session

from src.apis.api_utilidades import json_body
from src.schemas.usuario_schema import ROL_ADMIN, catalogo_roles
from src.security.dependencies import login_requerido, rol_requerido
from src.security.errors import responder
from src.services import usuarios_service

usuarios_bp = Blueprint("usuarios", __name__)


@usuarios_bp.route("/api/usuarios")
@login_requerido
@rol_requerido(ROL_ADMIN)
def usuarios_listar():
    estado = request.args.get("estado") or None
    return jsonify({"usuarios": usuarios_service.listar_usuarios(estado),
                    "yo": session["usuario_id"]})


@usuarios_bp.route("/api/usuarios/roles")
@login_requerido
@rol_requerido(ROL_ADMIN)
def usuarios_roles():
    return jsonify({"roles": catalogo_roles()})


@usuarios_bp.route("/api/usuarios/<int:usuario_id>/rol", methods=["PUT"])
@login_requerido
@rol_requerido(ROL_ADMIN)
def usuarios_asignar_rol(usuario_id):
    rol = json_body().get("rol")
    return responder(
        lambda: usuarios_service.asignar_rol(session["usuario_id"], usuario_id, rol),
        mensaje_500="Error al asignar el rol.",
    )


@usuarios_bp.route("/api/usuarios/<int:usuario_id>/estado", methods=["PUT"])
@login_requerido
@rol_requerido(ROL_ADMIN)
def usuarios_cambiar_estado(usuario_id):
    estado = json_body().get("estado")
    return responder(
        lambda: usuarios_service.cambiar_estado(session["usuario_id"], usuario_id, estado),
        mensaje_500="Error al cambiar el estado de la cuenta.",
    )
