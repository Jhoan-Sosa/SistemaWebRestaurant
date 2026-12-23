"""Endpoints de navegación: panel principal y módulos placeholder.
Trasladado desde app.py sin cambiar las respuestas.

  GET /api/panel             → nombre, rol, módulos visibles y KPIs
  GET /api/modulo/<nombre>   → placeholder "próximamente" (404 si no existe)
"""
from flask import Blueprint, jsonify, session

from src.security.dependencies import login_requerido
from src.services import panel_service

panel_bp = Blueprint("panel", __name__)


@panel_bp.route("/api/panel")
@login_requerido
def panel():
    datos = panel_service.datos_panel(session["usuario_id"])
    return jsonify({"nombre": session.get("nombre"), **datos})


@panel_bp.route("/api/modulo/<nombre>")
@login_requerido
def modulo(nombre):
    datos = panel_service.modulo_placeholder(nombre)
    if datos is None:
        return jsonify({"error": "Módulo no encontrado."}), 404
    return jsonify(datos)
