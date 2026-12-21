"""Endpoints REST para RF-09: Módulo de finanzas.

Responsabilidad: Blueprint 'finanzas'. Delega en finanzas_*. Sesión
obligatoria (@login_requerido); CSRF de POST/PUT/DELETE en before_request global.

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

from auth import login_requerido
from db import get_db
from fechas_periodo import leer_periodo
from finanzas_balance import balance_periodo
from finanzas_caja_diaria import abrir_caja, cerrar_caja, listar_cajas, resumen_caja
from finanzas_cuentas_cobrar import listar_cuentas_cobrar
from finanzas_cuentas_pagar import listar_cuentas_pagar, listar_pagos_proveedores, registrar_pago_proveedor
from finanzas_egresos import ORIGENES_EGRESO, listar_egresos, registrar_egreso
from finanzas_ingresos import ORIGENES_INGRESO, listar_ingresos, registrar_ingreso
from finanzas_modelo import CATEGORIAS
from finanzas_movimientos import anular_movimiento
from finanzas_validaciones import (validar_anulacion, validar_apertura, validar_cierre,
                                   validar_movimiento, validar_pago_proveedor)
from rutas_utilidades import ejecutar_operacion, entero_query, json_body
from validaciones_comunes import fecha_iso
from ventas_metodo_pago import METODOS_PAGO

finanzas_bp = Blueprint("finanzas", __name__)


def _consulta_periodo(funcion):
    """Ejecuta una consulta que recibe (cur, desde, hasta); 422 si el período es inválido."""
    cur = get_db().cursor()
    try:
        desde, hasta = leer_periodo(cur)
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    return jsonify(funcion(cur, desde, hasta))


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
    return _consulta_periodo(lambda cur, d, h: listar_ingresos(cur, d, h, metodo))


@finanzas_bp.route("/api/finanzas/egresos")
@login_requerido
def finanzas_egresos():
    metodo = _metodo_query()
    return _consulta_periodo(lambda cur, d, h: listar_egresos(cur, d, h, metodo))


def _registrar(tipo: str, registrar):
    error, datos = validar_movimiento(json_body(), tipo)
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, "movimiento": registrar(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500=f"Error interno al registrar el {tipo}.",
    )


@finanzas_bp.route("/api/finanzas/ingresos", methods=["POST"])
@login_requerido
def finanzas_registrar_ingreso():
    return _registrar("ingreso", registrar_ingreso)


@finanzas_bp.route("/api/finanzas/egresos", methods=["POST"])
@login_requerido
def finanzas_registrar_egreso():
    return _registrar("egreso", registrar_egreso)


@finanzas_bp.route("/api/finanzas/movimientos/<int:movimiento_id>/anular", methods=["POST"])
@login_requerido
def finanzas_anular_movimiento(movimiento_id):
    error, motivo = validar_anulacion(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **anular_movimiento(db, session["usuario_id"], movimiento_id, motivo)},
        mensaje_500="Error interno al anular el movimiento.",
    )


@finanzas_bp.route("/api/finanzas/cuentas-cobrar")
@login_requerido
def finanzas_cuentas_cobrar():
    return jsonify(listar_cuentas_cobrar(get_db().cursor(), entero_query("cliente_id", None, minimo=1)))


@finanzas_bp.route("/api/finanzas/cuentas-pagar")
@login_requerido
def finanzas_cuentas_pagar():
    return jsonify(listar_cuentas_pagar(get_db().cursor(), entero_query("proveedor_id", None, minimo=1)))


@finanzas_bp.route("/api/finanzas/cuentas-pagar/pagos")
@login_requerido
def finanzas_pagos_proveedores():
    return jsonify(listar_pagos_proveedores(
        get_db().cursor(),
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
    db = get_db()
    return ejecutar_operacion(
        db, lambda: registrar_pago_proveedor(db, session["usuario_id"], datos),
        codigo_ok=201, mensaje_500="Error interno al registrar el pago al proveedor.",
    )


@finanzas_bp.route("/api/finanzas/balance")
@login_requerido
def finanzas_balance():
    return _consulta_periodo(balance_periodo)


@finanzas_bp.route("/api/finanzas/caja")
@login_requerido
def finanzas_caja():
    crudo = request.args.get("fecha")
    fecha = fecha_iso(crudo) if crudo else None
    if crudo and fecha is None:
        return jsonify({"error": "'fecha' debe tener el formato AAAA-MM-DD."}), 422
    return jsonify(resumen_caja(get_db().cursor(), fecha))


@finanzas_bp.route("/api/finanzas/caja/historial")
@login_requerido
def finanzas_caja_historial():
    return jsonify(listar_cajas(get_db().cursor(), entero_query("limit", 60, minimo=1, maximo=366)))


@finanzas_bp.route("/api/finanzas/caja/abrir", methods=["POST"])
@login_requerido
def finanzas_abrir_caja():
    error, datos = validar_apertura(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(db, lambda: abrir_caja(db, session["usuario_id"], datos),
                              codigo_ok=201, mensaje_500="Error interno al abrir la caja.")


@finanzas_bp.route("/api/finanzas/caja/cerrar", methods=["POST"])
@login_requerido
def finanzas_cerrar_caja():
    error, datos = validar_cierre(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(db, lambda: cerrar_caja(db, session["usuario_id"], datos),
                              mensaje_500="Error interno al cerrar la caja.")
