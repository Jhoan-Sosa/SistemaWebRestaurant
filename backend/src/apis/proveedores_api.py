"""Endpoints REST de proveedores. Trasladado desde proveedores_rutas.py.

Sesión obligatoria (@login_requerido); CSRF en el before_request global de main.py.

  GET    /api/proveedores                 ?buscar= &inactivos=1 &con_saldo=1
  POST   /api/proveedores                 registrar proveedor
  GET    /api/proveedores/<id>            datos + saldo por pagar + resumen de compras
  PUT    /api/proveedores/<id>            editar
  DELETE /api/proveedores/<id>            baja lógica (sin deuda ni órdenes abiertas)
  POST   /api/proveedores/<id>/reactivar
  GET    /api/proveedores/<id>/historial  órdenes de compra y compras/recepciones
"""
from flask import Blueprint, jsonify, session

from src.apis.api_utilidades import booleano_query, entero_query, json_body, texto_query
from src.schemas.proveedor_schema import validar_proveedor
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import proveedores_service

proveedores_bp = Blueprint("proveedores", __name__)


@proveedores_bp.route("/api/proveedores")
@login_requerido
def proveedores_listar():
    return jsonify(proveedores_service.listar_proveedores(
        buscar=texto_query("buscar"),
        incluir_inactivos=booleano_query("inactivos"),
        solo_con_saldo=booleano_query("con_saldo"),
    ))


@proveedores_bp.route("/api/proveedores", methods=["POST"])
@login_requerido
def proveedores_crear():
    error, datos = validar_proveedor(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **proveedores_service.crear_proveedor(session["usuario_id"], datos)},
        201, "Error interno al registrar el proveedor.",
    )


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>")
@login_requerido
def proveedores_obtener(proveedor_id):
    proveedor = proveedores_service.obtener_proveedor(proveedor_id)
    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado."}), 404
    return jsonify(proveedor)


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>", methods=["PUT"])
@login_requerido
def proveedores_actualizar(proveedor_id):
    data = json_body()
    return responder(
        lambda: {"ok": True, "proveedor": proveedores_service.actualizar_proveedor(proveedor_id, data)},
        200, "Error interno al actualizar el proveedor.",
    )


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>", methods=["DELETE"])
@login_requerido
def proveedores_eliminar(proveedor_id):
    return responder(lambda: {"ok": True, **proveedores_service.eliminar_proveedor(proveedor_id)},
                     200, "Error interno al dar de baja el proveedor.")


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>/reactivar", methods=["POST"])
@login_requerido
def proveedores_reactivar(proveedor_id):
    return responder(lambda: {"ok": True, **proveedores_service.reactivar_proveedor(proveedor_id)})


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>/historial")
@login_requerido
def proveedores_historial(proveedor_id):
    if not proveedores_service.obtener_proveedor(proveedor_id):
        return jsonify({"error": "Proveedor no encontrado."}), 404
    return jsonify(proveedores_service.historial_proveedor(
        proveedor_id, entero_query("limit", 100, minimo=1, maximo=500)))
