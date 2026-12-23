"""Endpoints REST de compras, órdenes de compra y recepciones. Trasladado desde compras_rutas.py.

Sesión obligatoria (@login_requerido); CSRF en el before_request global de main.py.

  GET  /api/compras                          ?limit= &offset= &proveedor_id= &orden_id=
  POST /api/compras                          compra directa (entrada inmediata de stock)
       {proveedor?, proveedor_id?, condicion_pago?, metodo_pago?, fecha_vencimiento?,
        notas?, items:[{producto_id, cantidad, costo_unitario}]}
  GET  /api/compras/<id>                     compra con detalle
  GET  /api/compras/ordenes                  ?estado=pendiente|parcial|recibida|cancelada|abiertas &proveedor_id=
  POST /api/compras/ordenes                  {proveedor_id, fecha_entrega?, condicion_pago?, notas?, items:[…]}
  GET  /api/compras/ordenes/<id>             orden + detalle (pedido/recibido/pendiente) + recepciones
  PUT  /api/compras/ordenes/<id>             editar (sólo si está pendiente)
  POST /api/compras/ordenes/<id>/cancelar    {motivo}
  POST /api/compras/ordenes/<id>/recepciones recibir mercancía → entrada automática de inventario
       {items:[{producto_id, cantidad, costo_unitario?}], metodo_pago?, fecha_vencimiento?, notas?}
"""
from flask import Blueprint, jsonify, request, session

from src.apis.api_utilidades import entero_query, json_body
from src.schemas.compra_schema import (ESTADOS_ORDEN, validar_cancelacion, validar_nueva_compra,
                                       validar_orden, validar_recepcion)
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import compras_service

compras_bp = Blueprint("compras", __name__)


@compras_bp.route("/api/compras")
@login_requerido
def compras_listar():
    return jsonify(compras_service.listar_compras(
        limit=entero_query("limit", 50, minimo=1, maximo=200),
        offset=entero_query("offset", 0),
        proveedor_id=entero_query("proveedor_id", None, minimo=1),
        orden_id=entero_query("orden_id", None, minimo=1),
    ))


@compras_bp.route("/api/compras", methods=["POST"])
@login_requerido
def compras_crear():
    error, datos = validar_nueva_compra(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, "compra": compras_service.crear_compra(session["usuario_id"], datos)},
        201, "Error interno al registrar la compra.",
    )


@compras_bp.route("/api/compras/<int:compra_id>")
@login_requerido
def compras_obtener(compra_id):
    compra = compras_service.obtener_compra(compra_id)
    if not compra:
        return jsonify({"error": "Compra no encontrada."}), 404
    return jsonify(compra)


# ---- órdenes de compra --------------------------------------------------

@compras_bp.route("/api/compras/ordenes")
@login_requerido
def ordenes_listar():
    estado = (request.args.get("estado") or "").strip()
    if estado and estado != "abiertas" and estado not in ESTADOS_ORDEN:
        return jsonify({"error": "Estado de orden inválido."}), 422
    return jsonify(compras_service.listar_ordenes(
        estado=estado or None,
        proveedor_id=entero_query("proveedor_id", None, minimo=1),
        limit=entero_query("limit", 100, minimo=1, maximo=500),
        offset=entero_query("offset", 0),
    ))


@compras_bp.route("/api/compras/ordenes", methods=["POST"])
@login_requerido
def ordenes_crear():
    error, datos = validar_orden(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, "orden": compras_service.crear_orden(session["usuario_id"], datos)},
        201, "Error interno al registrar la orden de compra.",
    )


@compras_bp.route("/api/compras/ordenes/<int:orden_id>")
@login_requerido
def ordenes_obtener(orden_id):
    orden = compras_service.obtener_orden(orden_id)
    if not orden:
        return jsonify({"error": "Orden de compra no encontrada."}), 404
    return jsonify(orden)


@compras_bp.route("/api/compras/ordenes/<int:orden_id>", methods=["PUT"])
@login_requerido
def ordenes_actualizar(orden_id):
    error, datos = validar_orden(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, "orden": compras_service.actualizar_orden(orden_id, datos)},
        200, "Error interno al actualizar la orden de compra.",
    )


@compras_bp.route("/api/compras/ordenes/<int:orden_id>/cancelar", methods=["POST"])
@login_requerido
def ordenes_cancelar(orden_id):
    error, motivo = validar_cancelacion(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **compras_service.cancelar_orden(orden_id, session["usuario_id"], motivo)},
        200, "Error interno al cancelar la orden de compra.",
    )


@compras_bp.route("/api/compras/ordenes/<int:orden_id>/recepciones", methods=["POST"])
@login_requerido
def ordenes_recibir(orden_id):
    error, datos = validar_recepcion(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **compras_service.recibir_orden(session["usuario_id"], orden_id, datos)},
        201, "Error interno al registrar la recepción.",
    )
