"""Endpoints REST de inventario: alertas, umbral y kardex (trasladado desde inventario_rutas.py).

Sesión obligatoria (@login_requerido); CSRF en el before_request global de main.py.

  GET  /api/inventario/alertas              ?umbral=N  (productos con stock bajo)
  GET  /api/inventario/umbral               umbral global
  PUT  /api/inventario/umbral               {"umbral": N}
  GET  /api/inventario/movimientos          ?producto_id= &tipo= &motivo= &limit= &offset=
  GET  /api/inventario/movimientos/opciones tipos y motivos
  POST /api/inventario/movimientos          entrada/salida manual
"""
from flask import Blueprint, jsonify, request, session

from src.apis.api_utilidades import entero_query, json_body
from src.schemas.inventario_schema import (
    MOTIVOS, MOTIVOS_MANUALES, TIPOS, validar_movimiento_manual, validar_umbral,
)
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import inventario_service

inventario_bp = Blueprint("inventario", __name__)


# ---- Alertas de stock bajo ----------------------------------------------

@inventario_bp.route("/api/inventario/alertas")
@login_requerido
def inventario_alertas():
    umbral = entero_query("umbral", defecto=None, minimo=0)
    return jsonify(inventario_service.listar_stock_bajo(umbral))


@inventario_bp.route("/api/inventario/umbral")
@login_requerido
def inventario_umbral():
    return jsonify({"umbral": inventario_service.obtener_umbral_global()})


@inventario_bp.route("/api/inventario/umbral", methods=["PUT"])
@login_requerido
def inventario_umbral_actualizar():
    valor = json_body().get("umbral")
    error = validar_umbral(valor)
    if error:
        return jsonify({"error": error}), 422
    return responder(lambda: {"ok": True,
                              "umbral": inventario_service.actualizar_umbral_global(int(valor))})


# ---- Movimientos --------------------------------------------------------

@inventario_bp.route("/api/inventario/movimientos")
@login_requerido
def movimientos_listar():
    tipo = request.args.get("tipo") or None
    motivo = request.args.get("motivo") or None
    if tipo and tipo not in TIPOS:
        return jsonify({"error": "Tipo de movimiento inválido."}), 422
    if motivo and motivo not in MOTIVOS:
        return jsonify({"error": "Motivo inválido."}), 422
    return jsonify(inventario_service.listar_movimientos(
        producto_id=entero_query("producto_id", minimo=1),
        tipo=tipo, motivo=motivo,
        limit=entero_query("limit", 100, minimo=1, maximo=500),
        offset=entero_query("offset", 0),
    ))


@inventario_bp.route("/api/inventario/movimientos/opciones")
@login_requerido
def movimientos_opciones():
    return jsonify({"tipos": TIPOS, "motivos": MOTIVOS, "motivos_manuales": MOTIVOS_MANUALES})


@inventario_bp.route("/api/inventario/movimientos", methods=["POST"])
@login_requerido
def movimientos_crear():
    error, datos = validar_movimiento_manual(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **inventario_service.registrar_movimiento_manual(
            session["usuario_id"], datos)},
        201, "Error interno al registrar el movimiento.",
    )
