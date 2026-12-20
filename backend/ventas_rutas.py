"""Endpoints REST para RF-05: Registro y gestión de ventas.

Responsabilidad: definir el Blueprint 'ventas' con todas las rutas de la API.
Delega la lógica a los módulos especializados (ventas_registro, ventas_consulta…).
La protección CSRF global (before_request en app.py) ya cubre estos endpoints.

Endpoints:
  GET  /api/ventas                   → listar ventas (filtro ?estado=activa|anulada)
  POST /api/ventas                   → registrar nueva venta
  GET  /api/ventas/<id>              → obtener venta con detalle
  POST /api/ventas/<id>/anular       → anular venta y revertir stock

Los endpoints de /api/productos se trasladaron a inventario_rutas.py
(Gestión de inventario) manteniendo la misma URL y los mismos campos.
POST /api/ventas acepta además (opcionales, RF-07):
  cliente_id, condicion_pago ('contado'|'credito'), monto_inicial.
"""
from flask import Blueprint, jsonify, request, session

from auth import login_requerido
from db import get_db
from ventas_anulacion import anular_venta
from ventas_consulta import listar_ventas, obtener_venta
from ventas_registro import crear_venta
from ventas_validaciones import validar_nueva_venta

ventas_bp = Blueprint("ventas", __name__)


# ---- Ventas ----------------------------------------------------------

@ventas_bp.route("/api/ventas")
@login_requerido
def ventas():
    estado = request.args.get("estado") or None
    limit  = min(int(request.args.get("limit",  50)), 200)
    offset = int(request.args.get("offset", 0))
    cur = get_db().cursor()
    return jsonify(listar_ventas(cur, estado=estado, limit=limit, offset=offset))


@ventas_bp.route("/api/ventas", methods=["POST"])
@login_requerido
def nueva_venta():
    data  = request.get_json(silent=True) or {}
    error = validar_nueva_venta(data)
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    try:
        venta = crear_venta(db, session["usuario_id"], data)
        return jsonify({"ok": True, "venta": venta}), 201
    except ValueError as e:
        db.rollback()
        return jsonify({"error": str(e)}), 422
    except Exception:
        db.rollback()
        return jsonify({"error": "Error interno al registrar la venta."}), 500


@ventas_bp.route("/api/ventas/<int:venta_id>")
@login_requerido
def detalle_venta(venta_id):
    cur   = get_db().cursor()
    venta = obtener_venta(cur, venta_id)
    if not venta:
        return jsonify({"error": "Venta no encontrada."}), 404
    return jsonify(venta)


@ventas_bp.route("/api/ventas/<int:venta_id>/anular", methods=["POST"])
@login_requerido
def anular(venta_id):
    db = get_db()
    try:
        resultado = anular_venta(db, venta_id, session["usuario_id"])
        return jsonify(resultado)
    except ValueError as e:
        db.rollback()
        return jsonify({"error": str(e)}), 422
    except Exception:
        db.rollback()
        return jsonify({"error": "Error interno al anular la venta."}), 500
