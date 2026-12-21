"""Endpoints REST de Compras: compras directas, órdenes de compra y recepción de mercancía.

Responsabilidad: Blueprint 'compras'. Delega en compras_*. Sesión obligatoria
(@login_requerido); CSRF de POST/PUT/DELETE en before_request global.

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

from auth import login_requerido
from compras_consulta import listar_compras, listar_ordenes, obtener_compra, obtener_orden
from compras_modelo import ESTADOS_ORDEN
from compras_orden import actualizar_orden, cancelar_orden, crear_orden
from compras_recepcion import recibir_orden
from compras_registro import crear_compra
from compras_validaciones import validar_cancelacion, validar_nueva_compra, validar_orden, validar_recepcion
from db import get_db
from rutas_utilidades import ejecutar_operacion, entero_query, json_body

compras_bp = Blueprint("compras", __name__)


@compras_bp.route("/api/compras")
@login_requerido
def compras_listar():
    return jsonify(listar_compras(
        get_db().cursor(),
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
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, "compra": crear_compra(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500="Error interno al registrar la compra.",
    )


@compras_bp.route("/api/compras/<int:compra_id>")
@login_requerido
def compras_obtener(compra_id):
    compra = obtener_compra(get_db().cursor(), compra_id)
    if not compra:
        return jsonify({"error": "Compra no encontrada."}), 404
    return jsonify(compra)


# ---- órdenes de compra -------------------------------------------------

@compras_bp.route("/api/compras/ordenes")
@login_requerido
def ordenes_listar():
    estado = (request.args.get("estado") or "").strip()
    if estado and estado != "abiertas" and estado not in ESTADOS_ORDEN:
        return jsonify({"error": "Estado de orden inválido."}), 422
    return jsonify(listar_ordenes(
        get_db().cursor(), estado=estado or None,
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
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, "orden": crear_orden(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500="Error interno al registrar la orden de compra.",
    )


@compras_bp.route("/api/compras/ordenes/<int:orden_id>")
@login_requerido
def ordenes_obtener(orden_id):
    orden = obtener_orden(get_db().cursor(), orden_id)
    if not orden:
        return jsonify({"error": "Orden de compra no encontrada."}), 404
    return jsonify(orden)


@compras_bp.route("/api/compras/ordenes/<int:orden_id>", methods=["PUT"])
@login_requerido
def ordenes_actualizar(orden_id):
    error, datos = validar_orden(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, "orden": actualizar_orden(db, orden_id, datos)},
        mensaje_500="Error interno al actualizar la orden de compra.",
    )


@compras_bp.route("/api/compras/ordenes/<int:orden_id>/cancelar", methods=["POST"])
@login_requerido
def ordenes_cancelar(orden_id):
    error, motivo = validar_cancelacion(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **cancelar_orden(db, orden_id, session["usuario_id"], motivo)},
        mensaje_500="Error interno al cancelar la orden de compra.",
    )


@compras_bp.route("/api/compras/ordenes/<int:orden_id>/recepciones", methods=["POST"])
@login_requerido
def ordenes_recibir(orden_id):
    error, datos = validar_recepcion(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **recibir_orden(db, session["usuario_id"], orden_id, datos)},
        codigo_ok=201, mensaje_500="Error interno al registrar la recepción.",
    )
