"""Endpoints REST para RF-05: Registro y gestión de ventas.

Responsabilidad: definir el Blueprint 'ventas' con todas las rutas de la API.
Delega la lógica a los módulos especializados (ventas_registro, ventas_consulta…).
La protección CSRF global (before_request en app.py) ya cubre estos endpoints.

Endpoints:
  GET  /api/productos                → listar productos activos del catálogo
  POST /api/productos                → crear producto en el catálogo
  GET  /api/ventas                   → listar ventas (filtro ?estado=activa|anulada)
  POST /api/ventas                   → registrar nueva venta
  GET  /api/ventas/<id>              → obtener venta con detalle
  POST /api/ventas/<id>/anular       → anular venta y revertir stock
"""
from flask import Blueprint, jsonify, request, session

from auth import login_requerido
from db import get_db
from ventas_anulacion import anular_venta
from ventas_consulta import listar_productos_activos, listar_ventas, obtener_venta
from ventas_registro import crear_venta
from ventas_validaciones import validar_nueva_venta, validar_nuevo_producto

ventas_bp = Blueprint("ventas", __name__)


# ---- Productos -------------------------------------------------------

@ventas_bp.route("/api/productos")
@login_requerido
def productos():
    cur = get_db().cursor()
    return jsonify(listar_productos_activos(cur))


@ventas_bp.route("/api/productos", methods=["POST"])
@login_requerido
def nuevo_producto():
    data  = request.get_json(silent=True) or {}
    error = validar_nuevo_producto(data)
    if error:
        return jsonify({"error": error}), 422
    db  = get_db()
    cur = db.cursor()
    try:
        cur.execute(
            """INSERT INTO productos (codigo, nombre, descripcion, precio_unitario, stock, categoria)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
            (
                data["codigo"].strip(),
                data["nombre"].strip(),
                data.get("descripcion", "").strip(),
                float(data["precio_unitario"]),
                int(data.get("stock", 0)),
                data.get("categoria", "general").strip(),
            ),
        )
        producto_id = cur.fetchone()["id"]
        db.commit()
        return jsonify({"ok": True, "id": producto_id}), 201
    except Exception:
        db.rollback()
        return jsonify({"error": "No se pudo crear el producto (¿código duplicado?)."}), 422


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
