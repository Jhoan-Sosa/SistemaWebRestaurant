"""Lógica de negocio del inventario: kardex, movimientos manuales y alertas.

Trasladado desde inventario_movimientos.py (reglas de entradas/salidas) e
inventario_alertas.py (umbral efectivo y stock bajo).

registrar_entrada / registrar_salida son el ÚNICO camino para cambiar
productos.stock. Reciben un cursor y operan dentro de la transacción del
llamador (no hacen commit): así una venta, una compra o un alta de producto
y su movimiento se confirman o revierten juntos.

Umbral efectivo de cada producto (de mayor a menor prioridad):
  1. productos_stock_minimo.stock_minimo (umbral propio)
  2. ?umbral=N de la consulta (sobrescribe el global sólo en esa consulta)
  3. inventario_parametros['umbral_stock_bajo'] (global, editable por API)
Regla: stock_bajo ⇔ stock <= umbral_efectivo.
"""
from src.repository import inventario_repository as repo
from src.repository.base_repository import cursor, transaccion


# ---- kardex (dentro de la transacción del llamador) ---------------------

def _movimiento(cur, producto_id, tipo, motivo, cantidad, stock_nuevo,
                usuario_id, referencia_tipo, referencia_id, notas) -> int:
    stock_anterior = stock_nuevo - cantidad if tipo == "entrada" else stock_nuevo + cantidad
    return repo.insertar_movimiento(cur, producto_id, tipo, motivo, cantidad, stock_anterior,
                                    stock_nuevo, referencia_tipo, referencia_id, usuario_id,
                                    notas or "")


def registrar_entrada(cur, producto_id: int, cantidad: int, motivo: str,
                      usuario_id: int | None, referencia_tipo: str | None = None,
                      referencia_id: int | None = None, notas: str = "") -> dict:
    """Suma stock y registra el movimiento. Lanza ValueError si el producto no existe."""
    fila = repo.sumar_stock(cur, producto_id, cantidad)
    if not fila:
        raise ValueError(f"Producto ID {producto_id} no encontrado.")
    mov_id = _movimiento(cur, producto_id, "entrada", motivo, cantidad, fila["stock"],
                         usuario_id, referencia_tipo, referencia_id, notas)
    return {"movimiento_id": mov_id, "producto_id": producto_id, "stock": fila["stock"]}


def registrar_salida(cur, producto_id: int, cantidad: int, motivo: str,
                     usuario_id: int | None, referencia_tipo: str | None = None,
                     referencia_id: int | None = None, notas: str = "") -> dict:
    """Resta stock (sólo si alcanza) y registra el movimiento. Lanza ValueError si no alcanza."""
    fila = repo.restar_stock(cur, producto_id, cantidad)
    if not fila:
        prod = repo.nombre_y_stock(cur, producto_id)
        if not prod:
            raise ValueError(f"Producto ID {producto_id} no encontrado.")
        raise ValueError(
            f"Stock insuficiente para '{prod['nombre']}': "
            f"disponible {prod['stock']}, solicitado {cantidad}."
        )
    mov_id = _movimiento(cur, producto_id, "salida", motivo, cantidad, fila["stock"],
                         usuario_id, referencia_tipo, referencia_id, notas)
    return {"movimiento_id": mov_id, "producto_id": producto_id, "stock": fila["stock"]}


# ---- movimientos manuales -----------------------------------------------

def registrar_movimiento_manual(usuario_id: int, datos: dict) -> dict:
    """Entrada/salida manual (ajuste, merma, consumo interno, devolución)."""
    with transaccion() as cur:
        prod = repo.producto_activo(cur, datos["producto_id"])
        if not prod:
            raise ValueError("Producto no encontrado.")
        if not prod["activo"]:
            raise ValueError("El producto está dado de baja.")
        registrar = registrar_entrada if datos["tipo"] == "entrada" else registrar_salida
        return registrar(cur, datos["producto_id"], datos["cantidad"], datos["motivo"],
                         usuario_id, notas=datos.get("notas", ""))


def listar_movimientos(producto_id: int | None = None, tipo: str | None = None,
                       motivo: str | None = None, limit: int = 100, offset: int = 0) -> list[dict]:
    return repo.listar_movimientos(cursor(), producto_id, tipo, motivo, limit, offset)


# ---- umbral y alertas ---------------------------------------------------

def obtener_umbral_global(cur=None) -> int:
    return repo.umbral_global(cur or cursor())


def actualizar_umbral_global(valor: int) -> int:
    with transaccion() as cur:
        repo.guardar_umbral_global(cur, valor)
    return valor


def listar_stock_bajo(umbral: int | None = None) -> dict:
    """Umbral aplicado y productos en alerta (los más críticos primero)."""
    cur = cursor()
    umbral_base = umbral if umbral is not None else repo.umbral_global(cur)
    productos = repo.listar_stock_bajo(cur, umbral_base)
    return {"umbral_global": umbral_base, "total": len(productos), "productos": productos}


def contar_stock_bajo(cur) -> int:
    return repo.contar_stock_bajo(cur, repo.umbral_global(cur))
