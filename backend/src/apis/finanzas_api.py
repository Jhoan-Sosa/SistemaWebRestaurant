"""Endpoints REST de finanzas (RF-09). Trasladado desde finanzas_rutas.py.

Sesión obligatoria (@login_requerido); CSRF en el before_request global de main.py.

  GET  /api/finanzas/opciones                     categorías, orígenes y métodos de pago
  GET  /api/finanzas/ingresos                     ?desde= &hasta= &metodo=
  POST /api/finanzas/ingresos                     {categoria, concepto, monto, metodo_pago, fecha?, notas?}
  GET  /api/finanzas/egresos                      ?desde= &hasta= &metodo=
  POST /api/finanzas/egresos                      {categoria, concepto, monto, metodo_pago, fecha?, notas?}
  POST /api/finanzas/movimientos/<id>/anular      {motivo}   (sólo ingresos/egresos manuales)
  GET  /api/finanzas/cuentas-cobrar               ?cliente_id=
  GET  /api/finanzas/cuentas-pagar                ?proveedor_id=
  GET  /api/finanzas/cuentas-pagar/pagos          ?proveedor_id= &compra_id=
  POST /api/finanzas/cuentas-pagar/pagos          {compra_id, monto, metodo_pago, notas?}
  GET  /api/finanzas/balance                      ?desde= &hasta=
  GET  /api/finanzas/caja                         ?fecha=   (por defecto hoy)
  GET  /api/finanzas/caja/historial
  POST /api/finanzas/caja/abrir                   {monto_apertura, notas?}
  POST /api/finanzas/caja/cerrar                  {monto_contado, fecha?, notas?}
"""
from flask import Blueprint, jsonify, request, session

from src.apis.api_utilidades import entero_query, json_body, periodo_query
from src.schemas.comun_schema import fecha_iso
from src.schemas.finanzas_schema import (CATEGORIAS, ORIGENES_EGRESO, ORIGENES_INGRESO,
                                         validar_anulacion, validar_apertura, validar_cierre,
                                         validar_movimiento, validar_pago_proveedor)
from src.schemas.venta_schema import METODOS_PAGO
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import finanzas_service

finanzas_bp = Blueprint("finanzas", __name__)


def _consulta_periodo(funcion):
    """Ejecuta una consulta que recibe (desde, hasta); 422 si el período es inválido."""
    try:
        desde, hasta = periodo_query()
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    return jsonify(funcion(desde, hasta))


def _metodo_query() -> str | None:
    metodo = (request.args.get("metodo") or "").strip()
    return metodo if metodo in METODOS_PAGO else None


@finanzas_bp.route("/api/finanzas/opciones")
@login_requerido
def finanzas_opciones():
    return jsonify({
        "categorias": {tipo: list(c) for tipo, c in CATEGORIAS.items()},
        "origenes_ingreso": ORIGENES_INGRESO,
        "origenes_egreso": ORIGENES_EGRESO,
        "metodos_pago": list(METODOS_PAGO),
    })


@finanzas_bp.route("/api/finanzas/ingresos")
@login_requerido
def finanzas_ingresos():
    metodo = _metodo_query()
    return _consulta_periodo(lambda d, h: finanzas_service.listar_ingresos(d, h, metodo))


@finanzas_bp.route("/api/finanzas/egresos")
@login_requerido
def finanzas_egresos():
    metodo = _metodo_query()
    return _consulta_periodo(lambda d, h: finanzas_service.listar_egresos(d, h, metodo))


def _registrar(tipo: str):
    error, datos = validar_movimiento(json_body(), tipo)
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, "movimiento": finanzas_service.registrar_movimiento(
            session["usuario_id"], tipo, datos)},
        201, f"Error interno al registrar el {tipo}.",
    )


@finanzas_bp.route("/api/finanzas/ingresos", methods=["POST"])
@login_requerido
def finanzas_registrar_ingreso():
    return _registrar("ingreso")


@finanzas_bp.route("/api/finanzas/egresos", methods=["POST"])
@login_requerido
def finanzas_registrar_egreso():
    return _registrar("egreso")


@finanzas_bp.route("/api/finanzas/movimientos/<int:movimiento_id>/anular", methods=["POST"])
@login_requerido
def finanzas_anular_movimiento(movimiento_id):
    error, motivo = validar_anulacion(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **finanzas_service.anular_movimiento(
            session["usuario_id"], movimiento_id, motivo)},
        200, "Error interno al anular el movimiento.",
    )


@finanzas_bp.route("/api/finanzas/cuentas-cobrar")
@login_requerido
def finanzas_cuentas_cobrar():
    return jsonify(finanzas_service.listar_cuentas_cobrar(entero_query("cliente_id", None, minimo=1)))


@finanzas_bp.route("/api/finanzas/cuentas-pagar")
@login_requerido
def finanzas_cuentas_pagar():
    return jsonify(finanzas_service.listar_cuentas_pagar(entero_query("proveedor_id", None, minimo=1)))


@finanzas_bp.route("/api/finanzas/cuentas-pagar/pagos")
@login_requerido
def finanzas_pagos_proveedores():
    return jsonify(finanzas_service.listar_pagos_proveedores(
        proveedor_id=entero_query("proveedor_id", None, minimo=1),
        compra_id=entero_query("compra_id", None, minimo=1),
        limit=entero_query("limit", 100, minimo=1, maximo=500),
    ))


@finanzas_bp.route("/api/finanzas/cuentas-pagar/pagos", methods=["POST"])
@login_requerido
def finanzas_registrar_pago_proveedor():
    error, datos = validar_pago_proveedor(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: finanzas_service.registrar_pago_proveedor(session["usuario_id"], datos),
        201, "Error interno al registrar el pago al proveedor.",
    )


@finanzas_bp.route("/api/finanzas/balance")
@login_requerido
def finanzas_balance():
    return _consulta_periodo(finanzas_service.balance_periodo)


@finanzas_bp.route("/api/finanzas/caja")
@login_requerido
def finanzas_caja():
    crudo = request.args.get("fecha")
    fecha = fecha_iso(crudo) if crudo else None
    if crudo and fecha is None:
        return jsonify({"error": "'fecha' debe tener el formato AAAA-MM-DD."}), 422
    return jsonify(finanzas_service.resumen_caja(fecha))


@finanzas_bp.route("/api/finanzas/caja/historial")
@login_requerido
def finanzas_caja_historial():
    return jsonify(finanzas_service.listar_cajas(entero_query("limit", 60, minimo=1, maximo=366)))


@finanzas_bp.route("/api/finanzas/caja/abrir", methods=["POST"])
@login_requerido
def finanzas_abrir_caja():
    error, datos = validar_apertura(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(lambda: finanzas_service.abrir_caja(session["usuario_id"], datos),
                     201, "Error interno al abrir la caja.")


@finanzas_bp.route("/api/finanzas/caja/cerrar", methods=["POST"])
@login_requerido
def finanzas_cerrar_caja():
    error, datos = validar_cierre(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(lambda: finanzas_service.cerrar_caja(session["usuario_id"], datos),
                     200, "Error interno al cerrar la caja.")
