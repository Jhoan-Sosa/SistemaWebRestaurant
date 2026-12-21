"""Endpoints REST de la Gestión de proveedores.

Responsabilidad: Blueprint 'proveedores'. Delega en proveedores_*. Sesión
obligatoria (@login_requerido); CSRF de POST/PUT/DELETE en before_request global.

  GET    /api/proveedores                 ?buscar= &inactivos=1 &con_saldo=1
  POST   /api/proveedores                 registrar proveedor
  GET    /api/proveedores/<id>            datos + saldo por pagar + resumen de compras
  PUT    /api/proveedores/<id>            editar
  DELETE /api/proveedores/<id>            baja lógica (sin deuda ni órdenes abiertas)
  POST   /api/proveedores/<id>/reactivar
  GET    /api/proveedores/<id>/historial  órdenes de compra y compras/recepciones
"""
from flask import Blueprint, jsonify, request, session

from auth import login_requerido
from db import get_db
from proveedores_consulta import historial_proveedor, listar_proveedores, obtener_proveedor
from proveedores_eliminacion import eliminar_proveedor, reactivar_proveedor
from proveedores_registro import actualizar_proveedor, crear_proveedor
from proveedores_validaciones import validar_proveedor
from rutas_utilidades import booleano_query, ejecutar_operacion, entero_query, json_body

proveedores_bp = Blueprint("proveedores", __name__)


@proveedores_bp.route("/api/proveedores")
@login_requerido
def proveedores_listar():
    return jsonify(listar_proveedores(
        get_db().cursor(),
        buscar=(request.args.get("buscar") or "").strip() or None,
        incluir_inactivos=booleano_query("inactivos"),
        solo_con_saldo=booleano_query("con_saldo"),
    ))


@proveedores_bp.route("/api/proveedores", methods=["POST"])
@login_requerido
def proveedores_crear():
    error, datos = validar_proveedor(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **crear_proveedor(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500="Error interno al registrar el proveedor.",
    )


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>")
@login_requerido
def proveedores_obtener(proveedor_id):
    proveedor = obtener_proveedor(get_db().cursor(), proveedor_id)
    if not proveedor:
        return jsonify({"error": "Proveedor no encontrado."}), 404
    return jsonify(proveedor)


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>", methods=["PUT"])
@login_requerido
def proveedores_actualizar(proveedor_id):
    data = json_body()
    db = get_db()

    def operar():
        actualizar_proveedor(db, proveedor_id, data)
        return {"ok": True, "proveedor": obtener_proveedor(db.cursor(), proveedor_id)}

    return ejecutar_operacion(db, operar, mensaje_500="Error interno al actualizar el proveedor.")


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>", methods=["DELETE"])
@login_requerido
def proveedores_eliminar(proveedor_id):
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, **eliminar_proveedor(db, proveedor_id)},
                              mensaje_500="Error interno al dar de baja el proveedor.")


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>/reactivar", methods=["POST"])
@login_requerido
def proveedores_reactivar(proveedor_id):
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, **reactivar_proveedor(db, proveedor_id)})


@proveedores_bp.route("/api/proveedores/<int:proveedor_id>/historial")
@login_requerido
def proveedores_historial(proveedor_id):
    cur = get_db().cursor()
    if not obtener_proveedor(cur, proveedor_id):
        return jsonify({"error": "Proveedor no encontrado."}), 404
    return jsonify(historial_proveedor(cur, proveedor_id, entero_query("limit", 100, minimo=1, maximo=500)))
