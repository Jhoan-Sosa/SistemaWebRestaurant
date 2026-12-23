"""Lógica de negocio de productos y categorías.

Trasladado desde productos_registro.py, productos_consulta.py,
productos_actualizacion.py, productos_eliminacion.py y productos_categorias.py.

Reglas:
  - Alta: la categoría debe existir; el producto nace con stock 0 y el stock
    inicial entra como movimiento 'stock_inicial' (kardex). Código autogenerado
    si no se envía.
  - Edición: un `stock` distinto al actual se registra como 'ajuste_manual'
    (entrada o salida) para que el kardex cuadre siempre con el stock.
  - Baja lógica (activo = FALSE): detalle_ventas, detalle_compras y el kardex
    referencian al producto; un DELETE físico rompería el historial.
  - Una categoría sólo se elimina si ningún producto activo la usa, y nunca la
    categoría por defecto.
"""
import secrets

from src.repository import productos_repository as repo
from src.repository.base_repository import ErrorDuplicado, cursor, transaccion
from src.schemas.inventario_schema import MOTIVO_AJUSTE, MOTIVO_STOCK_INICIAL
from src.schemas.producto_schema import CATEGORIA_POR_DEFECTO
from src.services import inventario_service

_CAMPOS_EDITABLES = ("codigo", "nombre", "descripcion", "precio_unitario", "categoria")


def _generar_codigo() -> str:
    return f"P-{secrets.token_hex(3).upper()}"


# ---- consultas ----------------------------------------------------------

def listar_productos(buscar: str | None = None, categoria: str | None = None,
                     incluir_inactivos: bool = False, solo_stock_bajo: bool = False) -> list[dict]:
    cur = cursor()
    umbral = inventario_service.obtener_umbral_global(cur)
    return repo.listar(cur, umbral, buscar, categoria, incluir_inactivos, solo_stock_bajo)


def obtener_producto(producto_id: int) -> dict | None:
    cur = cursor()
    return repo.obtener(cur, inventario_service.obtener_umbral_global(cur), producto_id)


# ---- alta, edición, baja ------------------------------------------------

def crear_producto(usuario_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        if not repo.categoria_existe(cur, datos["categoria"]):
            raise ValueError(f"La categoría '{datos['categoria']}' no existe. Créala primero.")

        codigo = datos.get("codigo") or _generar_codigo()
        try:
            producto_id = repo.insertar(cur, codigo, datos)
        except ErrorDuplicado:
            raise ValueError(f"Ya existe un producto con el código '{codigo}'.")

        if "stock_minimo" in datos:
            repo.guardar_stock_minimo(cur, producto_id, datos["stock_minimo"])

        stock_inicial = datos.get("stock", 0)
        if stock_inicial > 0:
            inventario_service.registrar_entrada(
                cur, producto_id, stock_inicial, MOTIVO_STOCK_INICIAL, usuario_id,
                notas="Stock inicial al registrar el producto")

    return {"id": producto_id, "codigo": codigo}


def actualizar_producto(usuario_id: int, producto_id: int, datos: dict) -> dict | None:
    """Aplica la edición y devuelve el producto actualizado."""
    with transaccion() as cur:
        actual = repo.bloquear(cur, producto_id)
        if not actual:
            raise LookupError("Producto no encontrado.")
        if not actual["activo"]:
            raise ValueError("El producto está dado de baja; no se puede editar.")

        if "categoria" in datos and not repo.categoria_existe(cur, datos["categoria"]):
            raise ValueError(f"La categoría '{datos['categoria']}' no existe.")

        valores = {c: datos[c] for c in _CAMPOS_EDITABLES if c in datos}
        if valores:
            try:
                repo.actualizar_campos(cur, producto_id, valores)
            except ErrorDuplicado:
                raise ValueError(f"Ya existe un producto con el código '{datos.get('codigo')}'.")

        if "stock_minimo" in datos:
            repo.guardar_stock_minimo(cur, producto_id, datos["stock_minimo"])

        if "stock" in datos:
            diferencia = datos["stock"] - actual["stock"]
            nota = "Ajuste desde la edición del producto"
            if diferencia > 0:
                inventario_service.registrar_entrada(cur, producto_id, diferencia, MOTIVO_AJUSTE,
                                                     usuario_id, notas=nota)
            elif diferencia < 0:
                inventario_service.registrar_salida(cur, producto_id, -diferencia, MOTIVO_AJUSTE,
                                                    usuario_id, notas=nota)

    return obtener_producto(producto_id)


def eliminar_producto(producto_id: int) -> dict:
    with transaccion() as cur:
        fila = repo.dar_de_baja(cur, producto_id)
        if not fila:
            if not repo.existe(cur, producto_id):
                raise LookupError("Producto no encontrado.")
            raise ValueError("El producto ya estaba dado de baja.")
    return {"id": fila["id"], "nombre": fila["nombre"]}


def reactivar_producto(producto_id: int) -> dict:
    with transaccion() as cur:
        fila = repo.reactivar(cur, producto_id)
        if not fila:
            raise LookupError("Producto no encontrado.")
    return {"id": fila["id"], "nombre": fila["nombre"]}


# ---- categorías ---------------------------------------------------------

def listar_categorias() -> list[dict]:
    return repo.listar_categorias(cursor())


def crear_categoria(datos: dict) -> dict:
    with transaccion() as cur:
        try:
            return repo.insertar_categoria(cur, datos["nombre"], datos["descripcion"])
        except ErrorDuplicado:
            raise ValueError(f"La categoría '{datos['nombre']}' ya existe.")


def eliminar_categoria(categoria_id: int) -> None:
    with transaccion() as cur:
        fila = repo.bloquear_categoria(cur, categoria_id)
        if not fila:
            raise LookupError("Categoría no encontrada.")
        if fila["nombre"] == CATEGORIA_POR_DEFECTO:
            raise ValueError("La categoría por defecto no se puede eliminar.")
        if repo.contar_activos_en_categoria(cur, fila["nombre"]) > 0:
            raise ValueError("No se puede eliminar: hay productos activos con esta categoría.")
        repo.borrar_categoria(cur, categoria_id)
