"""Acceso a datos del inventario: kardex, stock y umbral de stock bajo.

Trasladado desde inventario_modelo.py (DDL), inventario_movimientos.py (SQL
del kardex y del stock) e inventario_alertas.py (SQL de alertas y umbral).

Tablas:
  movimientos_inventario → kardex: una fila por cada entrada/salida de stock
  inventario_parametros  → parámetros clave/valor (ej. umbral_stock_bajo)
Relaciones:
  movimientos_inventario.producto_id → productos(id)
  movimientos_inventario.usuario_id  → usuarios(id)
  movimientos_inventario.(referencia_tipo, referencia_id) → origen del movimiento
      ('venta' → ventas.id, 'compra' → compras.id; relación polimórfica lógica)

sumar_stock / restar_stock son el ÚNICO SQL que modifica productos.stock; solo
los llama inventario_service. El UPDATE … RETURNING es atómico: dos ventas
concurrentes no pueden dejar el stock negativo.
init_inventario() debe ejecutarse DESPUÉS de ventas_repository.init_ventas().
"""
from src.repository.base_repository import filas_a_lista, nueva_conexion
from src.schemas.inventario_schema import UMBRAL_STOCK_BAJO_DEFECTO

CLAVE_UMBRAL = "umbral_stock_bajo"

# Expresión SQL reutilizable (alias p = productos, psm = productos_stock_minimo)
SQL_UMBRAL_EFECTIVO = "COALESCE(psm.stock_minimo, %s)"


# ---- esquema ------------------------------------------------------------

def init_inventario() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_inventario (
            id              SERIAL PRIMARY KEY,
            producto_id     INTEGER NOT NULL REFERENCES productos(id),
            tipo            TEXT NOT NULL CHECK (tipo IN ('entrada', 'salida')),
            motivo          TEXT NOT NULL,
            cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
            stock_anterior  INTEGER NOT NULL,
            stock_nuevo     INTEGER NOT NULL CHECK (stock_nuevo >= 0),
            referencia_tipo TEXT,
            referencia_id   INTEGER,
            usuario_id      INTEGER REFERENCES usuarios(id),
            notas           TEXT DEFAULT '',
            creado_en       TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_movimientos_producto
        ON movimientos_inventario (producto_id, creado_en DESC)
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_movimientos_referencia
        ON movimientos_inventario (referencia_tipo, referencia_id)
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS inventario_parametros (
            clave TEXT PRIMARY KEY,
            valor TEXT NOT NULL
        )
    """)
    cur.execute(
        """INSERT INTO inventario_parametros (clave, valor) VALUES ('umbral_stock_bajo', %s)
           ON CONFLICT (clave) DO NOTHING""",
        (str(UMBRAL_STOCK_BAJO_DEFECTO),),
    )

    conn.close()


# ---- umbral de stock bajo -----------------------------------------------

def umbral_global(cur) -> int:
    cur.execute("SELECT valor FROM inventario_parametros WHERE clave = %s", (CLAVE_UMBRAL,))
    fila = cur.fetchone()
    try:
        return int(fila["valor"]) if fila else UMBRAL_STOCK_BAJO_DEFECTO
    except (TypeError, ValueError):
        return UMBRAL_STOCK_BAJO_DEFECTO


def guardar_umbral_global(cur, valor: int) -> None:
    cur.execute(
        """INSERT INTO inventario_parametros (clave, valor) VALUES (%s, %s)
           ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor""",
        (CLAVE_UMBRAL, str(valor)),
    )


def listar_stock_bajo(cur, umbral: int) -> list[dict]:
    """Productos activos en alerta, los más críticos primero."""
    cur.execute(
        f"""SELECT p.id, p.codigo, p.nombre, p.categoria, p.stock, p.precio_unitario,
                   {SQL_UMBRAL_EFECTIVO} AS umbral,
                   (psm.stock_minimo IS NOT NULL) AS umbral_propio
            FROM productos p
            LEFT JOIN productos_stock_minimo psm ON psm.producto_id = p.id
            WHERE p.activo = TRUE AND p.stock <= {SQL_UMBRAL_EFECTIVO}
            ORDER BY p.stock ASC, p.nombre""",
        (umbral, umbral),
    )
    return filas_a_lista(cur.fetchall())


def contar_stock_bajo(cur, umbral: int) -> int:
    cur.execute(
        f"""SELECT COUNT(*) AS n FROM productos p
            LEFT JOIN productos_stock_minimo psm ON psm.producto_id = p.id
            WHERE p.activo = TRUE AND p.stock <= {SQL_UMBRAL_EFECTIVO}""",
        (umbral,),
    )
    return cur.fetchone()["n"]


# ---- stock y kardex -----------------------------------------------------

def sumar_stock(cur, producto_id: int, cantidad: int):
    """Suma stock; devuelve la fila (stock, nombre) o None si el producto no existe."""
    cur.execute(
        """UPDATE productos SET stock = stock + %s, actualizado_en = NOW()
           WHERE id = %s RETURNING stock, nombre""",
        (cantidad, producto_id),
    )
    return cur.fetchone()


def restar_stock(cur, producto_id: int, cantidad: int):
    """Resta stock sólo si alcanza; devuelve la fila (stock) o None."""
    cur.execute(
        """UPDATE productos SET stock = stock - %s, actualizado_en = NOW()
           WHERE id = %s AND stock >= %s RETURNING stock""",
        (cantidad, producto_id, cantidad),
    )
    return cur.fetchone()


def nombre_y_stock(cur, producto_id: int):
    cur.execute("SELECT nombre, stock FROM productos WHERE id = %s", (producto_id,))
    return cur.fetchone()


def producto_activo(cur, producto_id: int):
    """Fila con 'activo' del producto, o None si no existe."""
    cur.execute("SELECT activo FROM productos WHERE id = %s", (producto_id,))
    return cur.fetchone()


def insertar_movimiento(cur, producto_id, tipo, motivo, cantidad, stock_anterior, stock_nuevo,
                        referencia_tipo, referencia_id, usuario_id, notas) -> int:
    cur.execute(
        """INSERT INTO movimientos_inventario
               (producto_id, tipo, motivo, cantidad, stock_anterior, stock_nuevo,
                referencia_tipo, referencia_id, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (producto_id, tipo, motivo, cantidad, stock_anterior, stock_nuevo,
         referencia_tipo, referencia_id, usuario_id, notas),
    )
    return cur.fetchone()["id"]


def listar_movimientos(cur, producto_id: int | None, tipo: str | None,
                       motivo: str | None, limit: int, offset: int) -> list[dict]:
    """Historial de movimientos, del más reciente al más antiguo."""
    sql = """
        SELECT m.id, m.producto_id, p.nombre AS producto_nombre, p.codigo AS producto_codigo,
               m.tipo, m.motivo, m.cantidad, m.stock_anterior, m.stock_nuevo,
               m.referencia_tipo, m.referencia_id,
               CASE m.referencia_tipo
                   WHEN 'venta'  THEN (SELECT numero FROM ventas  WHERE id = m.referencia_id)
                   WHEN 'compra' THEN (SELECT numero FROM compras WHERE id = m.referencia_id)
               END AS referencia_numero,
               m.notas, m.creado_en, u.nombre AS usuario
        FROM movimientos_inventario m
        JOIN productos p ON p.id = m.producto_id
        LEFT JOIN usuarios u ON u.id = m.usuario_id
        WHERE 1=1
    """
    params: list = []
    if producto_id:
        sql += " AND m.producto_id = %s"
        params.append(producto_id)
    if tipo:
        sql += " AND m.tipo = %s"
        params.append(tipo)
    if motivo:
        sql += " AND m.motivo = %s"
        params.append(motivo)
    sql += " ORDER BY m.creado_en DESC, m.id DESC LIMIT %s OFFSET %s"
    params += [limit, offset]
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())
