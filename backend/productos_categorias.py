"""Gestión de categorías de productos.

Responsabilidad: listar, crear y eliminar categorías, y verificar que una
categoría exista antes de asignarla a un producto.
Una categoría sólo se elimina si ningún producto activo la usa.
"""
import psycopg2

from productos_modelo import CATEGORIA_POR_DEFECTO
from serializacion_json import fila_a_dict, filas_a_lista


def categoria_existe(cur, nombre: str) -> bool:
    cur.execute("SELECT 1 FROM categorias WHERE nombre = %s", (nombre,))
    return cur.fetchone() is not None


def listar_categorias(cur) -> list[dict]:
    cur.execute("""
        SELECT c.id, c.nombre, c.descripcion, c.creado_en,
               COUNT(p.id) FILTER (WHERE p.activo) AS productos
        FROM categorias c
        LEFT JOIN productos p ON p.categoria = c.nombre
        GROUP BY c.id
        ORDER BY c.nombre
    """)
    return filas_a_lista(cur.fetchall())


def crear_categoria(db, datos: dict) -> dict:
    cur = db.cursor()
    try:
        cur.execute(
            """INSERT INTO categorias (nombre, descripcion) VALUES (%s, %s)
               RETURNING id, nombre, descripcion, creado_en""",
            (datos["nombre"], datos["descripcion"]),
        )
    except psycopg2.errors.UniqueViolation:
        db.rollback()
        raise ValueError(f"La categoría '{datos['nombre']}' ya existe.")
    fila = fila_a_dict(cur.fetchone())
    db.commit()
    return fila


def eliminar_categoria(db, categoria_id: int) -> None:
    cur = db.cursor()
    cur.execute("SELECT nombre FROM categorias WHERE id = %s FOR UPDATE", (categoria_id,))
    fila = cur.fetchone()
    if not fila:
        raise LookupError("Categoría no encontrada.")
    if fila["nombre"] == CATEGORIA_POR_DEFECTO:
        raise ValueError("La categoría por defecto no se puede eliminar.")
    cur.execute(
        "SELECT COUNT(*) AS n FROM productos WHERE categoria = %s AND activo = TRUE",
        (fila["nombre"],),
    )
    if cur.fetchone()["n"] > 0:
        raise ValueError("No se puede eliminar: hay productos activos con esta categoría.")
    cur.execute("DELETE FROM categorias WHERE id = %s", (categoria_id,))
    db.commit()
