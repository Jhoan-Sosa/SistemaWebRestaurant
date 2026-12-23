"""Endpoints REST de productos y categorías (trasladado desde inventario_rutas.py).

Sesión obligatoria (@login_requerido); el CSRF de POST/PUT/DELETE lo valida el
before_request global de main.py. Mismas URL, campos y códigos que antes.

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
"""
from flask import Blueprint, jsonify, session

from src.apis.api_utilidades import booleano_query, json_body, texto_query
from src.schemas.producto_schema import CATEGORIA_POR_DEFECTO, validar_categoria, validar_producto
from src.security.dependencies import login_requerido
from src.security.errors import responder
from src.services import productos_service

productos_bp = Blueprint("productos", __name__)


# ---- Productos ----------------------------------------------------------

@productos_bp.route("/api/productos")
@login_requerido
def productos_listar():
    return jsonify(productos_service.listar_productos(
        buscar=texto_query("buscar"),
        categoria=texto_query("categoria"),
        incluir_inactivos=booleano_query("inactivos"),
        solo_stock_bajo=booleano_query("stock_bajo"),
    ))


@productos_bp.route("/api/productos", methods=["POST"])
@login_requerido
def productos_crear():
    data = json_body()
    data.setdefault("categoria", CATEGORIA_POR_DEFECTO)   # compatibilidad con el formulario de ventas
    error, datos = validar_producto(data)
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, **productos_service.crear_producto(session["usuario_id"], datos)},
        201, "Error interno al crear el producto.",
    )


@productos_bp.route("/api/productos/<int:producto_id>")
@login_requerido
def productos_obtener(producto_id):
    producto = productos_service.obtener_producto(producto_id)
    if not producto:
        return jsonify({"error": "Producto no encontrado."}), 404
    return jsonify(producto)


@productos_bp.route("/api/productos/<int:producto_id>", methods=["PUT"])
@login_requerido
def productos_actualizar(producto_id):
    error, datos = validar_producto(json_body(), parcial=True)
    if error:
        return jsonify({"error": error}), 422
    return responder(
        lambda: {"ok": True, "producto": productos_service.actualizar_producto(
            session["usuario_id"], producto_id, datos)},
        200, "Error interno al actualizar el producto.",
    )


@productos_bp.route("/api/productos/<int:producto_id>", methods=["DELETE"])
@login_requerido
def productos_eliminar(producto_id):
    return responder(lambda: {"ok": True, **productos_service.eliminar_producto(producto_id)},
                     200, "Error interno al eliminar el producto.")


@productos_bp.route("/api/productos/<int:producto_id>/reactivar", methods=["POST"])
@login_requerido
def productos_reactivar(producto_id):
    return responder(lambda: {"ok": True, **productos_service.reactivar_producto(producto_id)})


# ---- Categorías ---------------------------------------------------------

@productos_bp.route("/api/categorias")
@login_requerido
def categorias_listar():
    return jsonify(productos_service.listar_categorias())


@productos_bp.route("/api/categorias", methods=["POST"])
@login_requerido
def categorias_crear():
    error, datos = validar_categoria(json_body())
    if error:
        return jsonify({"error": error}), 422
    return responder(lambda: {"ok": True, "categoria": productos_service.crear_categoria(datos)}, 201)


@productos_bp.route("/api/categorias/<int:categoria_id>", methods=["DELETE"])
@login_requerido
def categorias_eliminar(categoria_id):
    def operar():
        productos_service.eliminar_categoria(categoria_id)
        return {"ok": True}
    return responder(operar)
