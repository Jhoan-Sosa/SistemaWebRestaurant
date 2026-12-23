"""Endpoints REST de clientes (RF-07). Trasladado desde clientes_rutas.py.

Sesión obligatoria (@login_requerido); CSRF en el before_request global de main.py.

  GET    /api/clientes                    ?buscar= &inactivos=1 &con_saldo=1
  GET    /api/clientes/tipos-documento
  POST   /api/clientes                    registrar cliente con datos de contacto
  GET    /api/clientes/<id>               datos + saldo + resumen de compras
  PUT    /api/clientes/<id>               editar
  DELETE /api/clientes/<id>               baja lógica (sólo si saldo = 0)
  POST   /api/clientes/<id>/reactivar
  GET    /api/clientes/<id>/historial     historial de compras ?limit= &offset=
  GET    /api/clientes/<id>/saldo         saldo pendiente + ventas pendientes
  GET    /api/clientes/<id>/pagos         pagos registrados
  POST   /api/clientes/<id>/pagos         registrar abono {monto, metodo_pago, venta_id?, notas?}
"""
from flask import Blueprint, jsonify, session

from src.apis.api_utilidades import booleano_query, entero_query, json_body, texto_query
from src.schemas.cliente_schema import TIPOS_DOCUMENTO, validar_cliente, validar_pago
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import clientes_service

clientes_bp = Blueprint("clientes", __name__)

_NO_ENCONTRADO = ({"error": "Cliente no encontrado."}, 404)


def _no_existe(cliente_id: int) -> bool:
    return clientes_service.obtener_cliente(cliente_id) is None


@clientes_bp.route("/api/clientes")
@login_requerido
def clientes_listar():
    return jsonify(clientes_service.listar_clientes(
        buscar=texto_query("buscar"),
        incluir_inactivos=booleano_query("inactivos"),
        solo_con_saldo=booleano_query("con_saldo"),
    ))


@clientes_bp.route("/api/clientes/tipos-documento")
@login_requerido
def clientes_tipos_documento():
    return jsonify(list(TIPOS_DOCUMENTO))


@clientes_bp.route("/api/clientes", methods=["POST"])
@login_requerido
def clientes_crear():
    error, datos = validar_cliente(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **clientes_service.crear_cliente(session["usuario_id"], datos)},
        201, "Error interno al registrar el cliente.",
    )


@clientes_bp.route("/api/clientes/<int:cliente_id>")
@login_requerido
def clientes_obtener(cliente_id):
    cliente = clientes_service.obtener_cliente_con_resumen(cliente_id)
    if not cliente:
        return jsonify(_NO_ENCONTRADO[0]), _NO_ENCONTRADO[1]
    return jsonify(cliente)


@clientes_bp.route("/api/clientes/<int:cliente_id>", methods=["PUT"])
@login_requerido
def clientes_actualizar(cliente_id):
    data = json_body()
    return responder(
        lambda: {"ok": True, "cliente": clientes_service.actualizar_cliente(cliente_id, data)},
        200, "Error interno al actualizar el cliente.",
    )


@clientes_bp.route("/api/clientes/<int:cliente_id>", methods=["DELETE"])
@login_requerido
def clientes_eliminar(cliente_id):
    return responder(lambda: {"ok": True, **clientes_service.eliminar_cliente(cliente_id)},
                     200, "Error interno al eliminar el cliente.")


@clientes_bp.route("/api/clientes/<int:cliente_id>/reactivar", methods=["POST"])
@login_requerido
def clientes_reactivar(cliente_id):
    return responder(lambda: {"ok": True, **clientes_service.reactivar_cliente(cliente_id)})


@clientes_bp.route("/api/clientes/<int:cliente_id>/historial")
@login_requerido
def clientes_historial(cliente_id):
    if _no_existe(cliente_id):
        return jsonify(_NO_ENCONTRADO[0]), _NO_ENCONTRADO[1]
    return jsonify(clientes_service.historial(
        cliente_id,
        limit=entero_query("limit", 100, minimo=1, maximo=500),
        offset=entero_query("offset", 0),
    ))


@clientes_bp.route("/api/clientes/<int:cliente_id>/saldo")
@login_requerido
def clientes_saldo(cliente_id):
    if _no_existe(cliente_id):
        return jsonify(_NO_ENCONTRADO[0]), _NO_ENCONTRADO[1]
    return jsonify(clientes_service.resumen_saldo(cliente_id))


@clientes_bp.route("/api/clientes/<int:cliente_id>/pagos")
@login_requerido
def clientes_pagos(cliente_id):
    if _no_existe(cliente_id):
        return jsonify(_NO_ENCONTRADO[0]), _NO_ENCONTRADO[1]
    return jsonify(clientes_service.listar_pagos(cliente_id))


@clientes_bp.route("/api/clientes/<int:cliente_id>/pagos", methods=["POST"])
@login_requerido
def clientes_registrar_pago(cliente_id):
    error, datos = validar_pago(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: clientes_service.registrar_abono(session["usuario_id"], cliente_id, datos),
        201, "Error interno al registrar el pago.",
    )
