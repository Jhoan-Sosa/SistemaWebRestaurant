"""Endpoints REST de la Gestión de inventario y productos.

Responsabilidad: definir el Blueprint 'inventario'. Delega en los módulos
productos_*, inventario_* y productos_categorias. Todos los endpoints exigen
sesión (@login_requerido); el CSRF de POST/PUT/DELETE lo valida el
before_request global de app.py.

Productos (CRUD):
  GET    /api/productos                  ?buscar= &categoria= &inactivos=1 &stock_bajo=1
  POST   /api/productos                  crear (stock inicial → entrada en kardex)
  GET    /api/productos/<id>
  PUT    /api/productos/<id>             editar (cambio de stock → ajuste en kardex)
  DELETE /api/productos/<id>             baja lógica
  POST   /api/productos/<id>/reactivar

Categorías:
  GET    /api/categorias
  POST   /api/categorias
  DELETE /api/categorias/<id>

Inventario:
  GET    /api/inventario/alertas         ?umbral=N  (productos con stock bajo)
  GET    /api/inventario/umbral          umbral global
  PUT    /api/inventario/umbral          {"umbral": N}
  GET    /api/inventario/movimientos     ?producto_id= &tipo= &motivo= &limit= &offset=
  POST   /api/inventario/movimientos     entrada/salida manual
"""
from flask import Blueprint, jsonify, request, session

from auth import login_requerido
from db import get_db
from inventario_alertas import actualizar_umbral_global, listar_stock_bajo, obtener_umbral_global
from inventario_movimientos import (
    MOTIVOS, MOTIVOS_MANUALES, TIPOS, listar_movimientos, registrar_movimiento_manual,
)
from inventario_validaciones import validar_movimiento_manual, validar_umbral
from productos_actualizacion import actualizar_producto
from productos_categorias import crear_categoria, eliminar_categoria, listar_categorias
from productos_consulta import listar_productos, obtener_producto
from productos_eliminacion import eliminar_producto, reactivar_producto
from productos_registro import crear_producto
from productos_validaciones import validar_categoria, validar_producto
from rutas_utilidades import booleano_query, ejecutar_operacion, entero_query, json_body

inventario_bp = Blueprint("inventario", __name__)


# ---- Productos -------------------------------------------------------

@inventario_bp.route("/api/productos")
@login_requerido
def productos_listar():
    cur = get_db().cursor()
    return jsonify(listar_productos(
        cur,
        buscar=(request.args.get("buscar") or "").strip() or None,
        categoria=(request.args.get("categoria") or "").strip() or None,
        incluir_inactivos=booleano_query("inactivos"),
        solo_stock_bajo=booleano_query("stock_bajo"),
    ))


@inventario_bp.route("/api/productos", methods=["POST"])
@login_requerido
def productos_crear():
    data = json_body()
    data.setdefault("categoria", "general")      # compatibilidad con el formulario de ventas
    error, datos = validar_producto(data)
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **crear_producto(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500="Error interno al crear el producto.",
    )


@inventario_bp.route("/api/productos/<int:producto_id>")
@login_requerido
def productos_obtener(producto_id):
    producto = obtener_producto(get_db().cursor(), producto_id)
    if not producto:
        return jsonify({"error": "Producto no encontrado."}), 404
    return jsonify(producto)


@inventario_bp.route("/api/productos/<int:producto_id>", methods=["PUT"])
@login_requerido
def productos_actualizar(producto_id):
    error, datos = validar_producto(json_body(), parcial=True)
    if error:
        return jsonify({"error": error}), 422
    db = get_db()

    def operar():
        actualizar_producto(db, session["usuario_id"], producto_id, datos)
        return {"ok": True, "producto": obtener_producto(db.cursor(), producto_id)}

    return ejecutar_operacion(db, operar, mensaje_500="Error interno al actualizar el producto.")


@inventario_bp.route("/api/productos/<int:producto_id>", methods=["DELETE"])
@login_requerido
def productos_eliminar(producto_id):
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **eliminar_producto(db, producto_id)},
        mensaje_500="Error interno al eliminar el producto.",
    )


@inventario_bp.route("/api/productos/<int:producto_id>/reactivar", methods=["POST"])
@login_requerido
def productos_reactivar(producto_id):
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, **reactivar_producto(db, producto_id)})


# ---- Categorías ------------------------------------------------------

@inventario_bp.route("/api/categorias")
@login_requerido
def categorias_listar():
    return jsonify(listar_categorias(get_db().cursor()))


@inventario_bp.route("/api/categorias", methods=["POST"])
@login_requerido
def categorias_crear():
    error, datos = validar_categoria(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, "categoria": crear_categoria(db, datos)},
                              codigo_ok=201)


@inventario_bp.route("/api/categorias/<int:categoria_id>", methods=["DELETE"])
@login_requerido
def categorias_eliminar(categoria_id):
    db = get_db()

    def operar():
        eliminar_categoria(db, categoria_id)
        return {"ok": True}

    return ejecutar_operacion(db, operar)


# ---- Alertas de stock bajo -------------------------------------------

@inventario_bp.route("/api/inventario/alertas")
@login_requerido
def inventario_alertas():
    umbral = entero_query("umbral", defecto=None, minimo=0)
    return jsonify(listar_stock_bajo(get_db().cursor(), umbral))


@inventario_bp.route("/api/inventario/umbral")
@login_requerido
def inventario_umbral():
    return jsonify({"umbral": obtener_umbral_global(get_db().cursor())})


@inventario_bp.route("/api/inventario/umbral", methods=["PUT"])
@login_requerido
def inventario_umbral_actualizar():
    valor = json_body().get("umbral")
    error = validar_umbral(valor)
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(db, lambda: {"ok": True, "umbral": actualizar_umbral_global(db, int(valor))})


# ---- Movimientos -----------------------------------------------------

@inventario_bp.route("/api/inventario/movimientos")
@login_requerido
def movimientos_listar():
    tipo = request.args.get("tipo") or None
    motivo = request.args.get("motivo") or None
    if tipo and tipo not in TIPOS:
        return jsonify({"error": "Tipo de movimiento inválido."}), 422
    if motivo and motivo not in MOTIVOS:
        return jsonify({"error": "Motivo inválido."}), 422
    return jsonify(listar_movimientos(
        get_db().cursor(),
        producto_id=entero_query("producto_id", minimo=1),
        tipo=tipo, motivo=motivo,
        limit=entero_query("limit", 100, minimo=1, maximo=500),
        offset=entero_query("offset", 0),
    ))


@inventario_bp.route("/api/inventario/movimientos/opciones")
@login_requerido
def movimientos_opciones():
    return jsonify({"tipos": TIPOS, "motivos": MOTIVOS, "motivos_manuales": MOTIVOS_MANUALES})


@inventario_bp.route("/api/inventario/movimientos", methods=["POST"])
@login_requerido
def movimientos_crear():
    error, datos = validar_movimiento_manual(json_body())
    if error:
        return jsonify({"error": error}), 422
    db = get_db()
    return ejecutar_operacion(
        db, lambda: {"ok": True, **registrar_movimiento_manual(db, session["usuario_id"], datos)},
        codigo_ok=201, mensaje_500="Error interno al registrar el movimiento.",
    )
