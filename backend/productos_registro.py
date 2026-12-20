"""Registro (alta) de productos.

Responsabilidad: crear un producto en una sola transacción:
  1. Verificar que la categoría exista.
  2. INSERT en productos con stock 0 (y código autogenerado si no se envía).
  3. Guardar el stock mínimo propio (opcional).
  4. Si hay stock inicial → movimiento de ENTRADA 'stock_inicial' (kardex).
  5. COMMIT. Ante cualquier error el llamador hace rollback.
"""
import secrets

import psycopg2

from inventario_movimientos import MOTIVO_STOCK_INICIAL, registrar_entrada
from productos_categorias import categoria_existe
from productos_stock_minimo import guardar_stock_minimo


def _generar_codigo() -> str:
    return f"P-{secrets.token_hex(3).upper()}"


def crear_producto(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()

    if not categoria_existe(cur, datos["categoria"]):
        raise ValueError(f"La categoría '{datos['categoria']}' no existe. Créala primero.")

    codigo = datos.get("codigo") or _generar_codigo()
    try:
        cur.execute(
            """INSERT INTO productos (codigo, nombre, descripcion, precio_unitario, stock, categoria)
               VALUES (%s, %s, %s, %s, 0, %s) RETURNING id""",
            (codigo, datos["nombre"], datos.get("descripcion", ""),
             datos["precio_unitario"], datos["categoria"]),
        )
    except psycopg2.errors.UniqueViolation:
        db.rollback()
        raise ValueError(f"Ya existe un producto con el código '{codigo}'.")
    producto_id = cur.fetchone()["id"]

    if "stock_minimo" in datos:
        guardar_stock_minimo(cur, producto_id, datos["stock_minimo"])

    stock_inicial = datos.get("stock", 0)
    if stock_inicial > 0:
        registrar_entrada(cur, producto_id, stock_inicial, MOTIVO_STOCK_INICIAL, usuario_id,
                          notas="Stock inicial al registrar el producto")

    db.commit()
    return {"id": producto_id, "codigo": codigo}
