"""Acceso a datos de productos y categorías.

Trasladado desde productos_modelo.py (DDL), productos_consulta.py,
productos_registro.py, productos_actualizacion.py, productos_eliminacion.py,
productos_categorias.py y productos_stock_minimo.py (su SQL).

Tablas (la tabla `productos` la crea ventas_repository.init_ventas):
  categorias             → catálogo de categorías válidas (id, nombre único…)
  productos_stock_minimo → umbral de stock bajo propio por producto (opcional)
Relaciones:
  productos.categoria (TEXT) ↔ categorias.nombre  (relación lógica validada en
      productos_service; no se altera `productos` para añadir FK)
  productos_stock_minimo.producto_id → productos(id) ON DELETE CASCADE
init_productos() debe ejecutarse DESPUÉS de ventas_repository.init_ventas().
"""
from src.repository.base_repository import fila_a_dict, filas_a_lista, nueva_conexion
from src.repository.inventario_repository import SQL_UMBRAL_EFECTIVO
from src.schemas.producto_schema import CATEGORIA_POR_DEFECTO

_SELECT_PRODUCTO = f"""
    SELECT p.id, p.codigo, p.nombre, p.descripcion, p.precio_unitario, p.stock,
           p.categoria, p.activo, p.creado_en, p.actualizado_en,
           psm.stock_minimo,
           {SQL_UMBRAL_EFECTIVO} AS umbral,
           (p.stock <= {SQL_UMBRAL_EFECTIVO}) AS stock_bajo
    FROM productos p
    LEFT JOIN productos_stock_minimo psm ON psm.producto_id = p.id
"""


# ---- esquema ------------------------------------------------------------

def init_productos() -> None:
    """Crea las tablas si no existen (idempotente, seguro en re-arranques)."""
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS categorias (
            id          SERIAL PRIMARY KEY,
            nombre      TEXT UNIQUE NOT NULL,
            descripcion TEXT DEFAULT '',
            creado_en   TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    # Sembrar: categoría por defecto + las que ya usen productos existentes,
    # para que los datos previos sigan siendo válidos.
    cur.execute(
        "INSERT INTO categorias (nombre) VALUES (%s) ON CONFLICT (nombre) DO NOTHING",
        (CATEGORIA_POR_DEFECTO,),
    )
    cur.execute("""
        INSERT INTO categorias (nombre)
        SELECT DISTINCT categoria FROM productos
        WHERE categoria IS NOT NULL AND TRIM(categoria) <> ''
        ON CONFLICT (nombre) DO NOTHING
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS productos_stock_minimo (
            producto_id  INTEGER PRIMARY KEY REFERENCES productos(id) ON DELETE CASCADE,
            stock_minimo INTEGER NOT NULL CHECK (stock_minimo >= 0)
        )
    """)

    conn.close()


# ---- productos: lectura -------------------------------------------------

def listar(cur, umbral: int, buscar: str | None, categoria: str | None,
           incluir_inactivos: bool, solo_stock_bajo: bool) -> list[dict]:
    sql = _SELECT_PRODUCTO + " WHERE 1=1"
    params: list = [umbral, umbral]
    if not incluir_inactivos:
        sql += " AND p.activo = TRUE"
    if buscar:
        sql += " AND (p.nombre ILIKE %s OR p.codigo ILIKE %s)"
        patron = f"%{buscar}%"
        params += [patron, patron]
    if categoria:
        sql += " AND p.categoria = %s"
        params.append(categoria)
    if solo_stock_bajo:
        sql += f" AND p.stock <= {SQL_UMBRAL_EFECTIVO}"
        params.append(umbral)
    sql += " ORDER BY p.activo DESC, p.nombre"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def obtener(cur, umbral: int, producto_id: int) -> dict | None:
    cur.execute(_SELECT_PRODUCTO + " WHERE p.id = %s", (umbral, umbral, producto_id))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def stock_activo(cur, producto_id: int):
    """Nombre y stock de un producto activo, o None (verificación de stock de ventas)."""
    cur.execute(
        "SELECT nombre, stock FROM productos WHERE id = %s AND activo = TRUE",
        (producto_id,),
    )
    return cur.fetchone()


def nombre_y_activo(cur, producto_id: int):
    """(nombre, activo) de un producto, o None (verificación de compras y órdenes)."""
    cur.execute("SELECT nombre, activo FROM productos WHERE id = %s", (producto_id,))
    return cur.fetchone()


def existe(cur, producto_id: int) -> bool:
    cur.execute("SELECT 1 FROM productos WHERE id = %s", (producto_id,))
    return cur.fetchone() is not None


# ---- productos: escritura -----------------------------------------------

def insertar(cur, codigo: str, datos: dict) -> int:
    """INSERT con stock 0 (el stock inicial entra por el kardex). Lanza ErrorDuplicado."""
    cur.execute(
        """INSERT INTO productos (codigo, nombre, descripcion, precio_unitario, stock, categoria)
           VALUES (%s, %s, %s, %s, 0, %s) RETURNING id""",
        (codigo, datos["nombre"], datos.get("descripcion", ""),
         datos["precio_unitario"], datos["categoria"]),
    )
    return cur.fetchone()["id"]


def bloquear(cur, producto_id: int):
    cur.execute("SELECT id, stock, activo FROM productos WHERE id = %s FOR UPDATE", (producto_id,))
    return cur.fetchone()


def actualizar_campos(cur, producto_id: int, valores: dict) -> None:
    """UPDATE de las columnas indicadas (nombres ya filtrados por el servicio). Lanza ErrorDuplicado."""
    asignaciones = ", ".join(f"{c} = %s" for c in valores)
    cur.execute(
        f"UPDATE productos SET {asignaciones}, actualizado_en = NOW() WHERE id = %s",
        list(valores.values()) + [producto_id],
    )


def dar_de_baja(cur, producto_id: int):
    """activo = FALSE sólo si estaba activo; devuelve (id, nombre) o None."""
    cur.execute(
        """UPDATE productos SET activo = FALSE, actualizado_en = NOW()
           WHERE id = %s AND activo = TRUE RETURNING id, nombre""",
        (producto_id,),
    )
    return cur.fetchone()


def reactivar(cur, producto_id: int):
    cur.execute(
        """UPDATE productos SET activo = TRUE, actualizado_en = NOW()
           WHERE id = %s RETURNING id, nombre""",
        (producto_id,),
    )
    return cur.fetchone()


def guardar_stock_minimo(cur, producto_id: int, stock_minimo: int | None) -> None:
    """Umbral propio del producto; None lo quita (vuelve a usar el umbral global)."""
    if stock_minimo is None:
        cur.execute("DELETE FROM productos_stock_minimo WHERE producto_id = %s", (producto_id,))
        return
    cur.execute(
        """INSERT INTO productos_stock_minimo (producto_id, stock_minimo) VALUES (%s, %s)
           ON CONFLICT (producto_id) DO UPDATE SET stock_minimo = EXCLUDED.stock_minimo""",
        (producto_id, stock_minimo),
    )


# ---- categorías ---------------------------------------------------------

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


def insertar_categoria(cur, nombre: str, descripcion: str) -> dict:
    """Lanza ErrorDuplicado si el nombre ya existe."""
    cur.execute(
        """INSERT INTO categorias (nombre, descripcion) VALUES (%s, %s)
           RETURNING id, nombre, descripcion, creado_en""",
        (nombre, descripcion),
    )
    return fila_a_dict(cur.fetchone())


def bloquear_categoria(cur, categoria_id: int):
    cur.execute("SELECT nombre FROM categorias WHERE id = %s FOR UPDATE", (categoria_id,))
    return cur.fetchone()


def contar_activos_en_categoria(cur, nombre: str) -> int:
    cur.execute(
        "SELECT COUNT(*) AS n FROM productos WHERE categoria = %s AND activo = TRUE",
        (nombre,),
    )
    return cur.fetchone()["n"]


def borrar_categoria(cur, categoria_id: int) -> None:
    cur.execute("DELETE FROM categorias WHERE id = %s", (categoria_id,))
