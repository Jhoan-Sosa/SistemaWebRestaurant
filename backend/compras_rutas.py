"""Endpoints REST del registro de compras (entradas automáticas de inventario).

Responsabilidad: Blueprint 'compras'. Sesión obligatoria; CSRF global.

  GET  /api/compras        ?limit= &offset=
  POST /api/compras        {proveedor, notas, items:[{producto_id, cantidad, costo_unitario}]}
  GET  /api/compras/<id>   compra con detalle
"""
from flask import Blueprint, jsonify, session

from auth import login_requerido
from compras_consulta import listar_compras, obtener_compra
from compras_registro import crear_compra
from compras_validaciones import validar_nueva_compra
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
