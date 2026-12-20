"""Endpoints REST para RF-07: Gestión de clientes.

Responsabilidad: Blueprint 'clientes'. Delega en clientes_*. Sesión
obligatoria (@login_requerido); CSRF de POST/PUT/DELETE en before_request global.

  GET    /api/clientes                    ?buscar= &inactivos=1 &con_saldo=1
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
from flask import Blueprint, jsonify, request, session

from auth import login_requerido
from clientes_actualizacion import actualizar_cliente
from clientes_consulta import historial_compras, listar_clientes, obtener_cliente, resumen_historial
from clientes_eliminacion import eliminar_cliente, reactivar_cliente
from clientes_registro import crear_cliente
from clientes_saldo import listar_pagos, registrar_abono, resumen_saldo
from clientes_validaciones import TIPOS_DOCUMENTO, validar_cliente, validar_pago
from db import get_db
from rutas_utilidades import booleano_query, ejecutar_operacion, entero_query, json_body

clientes_bp = Blueprint("clientes", __name__)


def _cliente_o_404(cur, cliente_id):
    cliente = obtener_cliente(cur, cliente_id)
    if not cliente:
        return None, (jsonify({"error": "Cliente no encontrado."}), 404)
    return cliente, None


@clientes_bp.route("/api/clientes")
@login_requerido
def clientes_listar():
    return jsonify(listar_clientes(
        get_db().cursor(),
        buscar=(request.args.get("buscar") or "").strip() or None,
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
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **crear_cliente(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500="Error interno al registrar el cliente.",
    )


@clientes_bp.route("/api/clientes/<int:cliente_id>")
@login_requerido
def clientes_obtener(cliente_id):
    cur = get_db().cursor()
    cliente, err = _cliente_o_404(cur, cliente_id)
    if err:
        return err
    cliente["resumen"] = resumen_historial(cur, cliente_id)
    return jsonify(cliente)


@clientes_bp.route("/api/clientes/<int:cliente_id>", methods=["PUT"])
@login_requerido
def clientes_actualizar(cliente_id):
    data = json_body()
    db = get_db()

    def operar():
        actualizar_cliente(db, cliente_id, data)
        return {"ok": True, "cliente": obtener_cliente(db.cursor(), cliente_id)}

    return ejecutar_operacion(db, operar, mensaje_500="Error interno al actualizar el cliente.")


@clientes_bp.route("/api/clientes/<int:cliente_id>", methods=["DELETE"])
@login_requerido
def clientes_eliminar(cliente_id):
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, **eliminar_cliente(db, cliente_id)},
                              mensaje_500="Error interno al eliminar el cliente.")


@clientes_bp.route("/api/clientes/<int:cliente_id>/reactivar", methods=["POST"])
@login_requerido
def clientes_reactivar(cliente_id):
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, **reactivar_cliente(db, cliente_id)})


@clientes_bp.route("/api/clientes/<int:cliente_id>/historial")
@login_requerido
def clientes_historial(cliente_id):
    cur = get_db().cursor()
    _, err = _cliente_o_404(cur, cliente_id)
    if err:
        return err
    return jsonify({
        "resumen": resumen_historial(cur, cliente_id),
        "ventas": historial_compras(
            cur, cliente_id,
            limit=entero_query("limit", 100, minimo=1, maximo=500),
            offset=entero_query("offset", 0),
        ),
    })


@clientes_bp.route("/api/clientes/<int:cliente_id>/saldo")
@login_requerido
def clientes_saldo(cliente_id):
    cur = get_db().cursor()
    _, err = _cliente_o_404(cur, cliente_id)
    if err:
        return err
    return jsonify(resumen_saldo(cur, cliente_id))


@clientes_bp.route("/api/clientes/<int:cliente_id>/pagos")
@login_requerido
def clientes_pagos(cliente_id):
    cur = get_db().cursor()
    _, err = _cliente_o_404(cur, cliente_id)
    if err:
        return err
    return jsonify(listar_pagos(cur, cliente_id))


@clientes_bp.route("/api/clientes/<int:cliente_id>/pagos", methods=["POST"])
@login_requerido
def clientes_registrar_pago(cliente_id):
    error, datos = validar_pago(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: registrar_abono(db, session["usuario_id"], cliente_id, datos),
        codigo_ok=201, mensaje_500="Error interno al registrar el pago.",
    )
