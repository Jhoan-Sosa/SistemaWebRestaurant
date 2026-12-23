"""Endpoints REST de ventas (RF-05). Trasladado desde ventas_rutas.py.

Responsabilidad: leer la petición, validar con venta_schema, llamar a
ventas_service y devolver JSON. No accede a la BD (API → service → repository).
La protección CSRF global (before_request en app.py) cubre estos endpoints.

Endpoints (mismas URL, campos y códigos que antes):
  GET  /api/ventas               → listar (filtro ?estado=activa|anulada, ?limit, ?offset)
  POST /api/ventas               → registrar venta (opcionales RF-07: cliente_id,
                                   condicion_pago 'contado'|'credito', monto_inicial)
  GET  /api/ventas/<id>          → venta con detalle
  POST /api/ventas/<id>/anular   → anular venta y revertir stock
Los endpoints de /api/productos están en inventario_rutas.py.
"""
from flask import Blueprint, jsonify, request, session

from src.schemas.venta_schema import validar_nueva_venta
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import ventas_service

ventas_bp = Blueprint("ventas", __name__)


@ventas_bp.route("/api/ventas")
@login_requerido
def ventas():
    estado = request.args.get("estado") or None
    limit  = min(int(request.args.get("limit",  50)), 200)
    offset = int(request.args.get("offset", 0))
    return jsonify(ventas_service.listar_ventas(estado=estado, limit=limit, offset=offset))


@ventas_bp.route("/api/ventas", methods=["POST"])
@login_requerido
def nueva_venta():
    data  = request.get_json(silent=True) or {}
    error = validar_nueva_venta(data)
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, "venta": ventas_service.crear_venta(session["usuario_id"], data)},
        201, "Error interno al registrar la venta.",
    )


@ventas_bp.route("/api/ventas/<int:venta_id>")
@login_requerido
def detalle_venta(venta_id):
    venta = ventas_service.obtener_venta(venta_id)
    if not venta:
        return jsonify({"error": "Venta no encontrada."}), 404
    return jsonify(venta)


@ventas_bp.route("/api/ventas/<int:venta_id>/anular", methods=["POST"])
@login_requerido
def anular(venta_id):
    return responder(
        lambda: ventas_service.anular_venta(venta_id, session["usuario_id"]),
        200, "Error interno al anular la venta.",
    )
