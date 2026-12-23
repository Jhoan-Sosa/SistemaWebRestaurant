"""Acceso a datos de ventas (RF-05).

Responsabilidad: todo el SQL de las tablas ventas y detalle_ventas, y la
creación de esas tablas al arrancar. Las funciones de consulta reciben un
cursor activo y no hacen commit: la transacción la abre el servicio con
base_repository.transaccion().

Contenido trasladado desde:
  ventas_modelo.py     → init_ventas (DDL, sin cambios)
  ventas_consulta.py   → listar, obtener_cabecera, obtener_detalle
  ventas_registro.py   → insertar_venta, insertar_detalle
  ventas_anulacion.py  → bloquear_venta, marcar_anulada
  ventas_inventario.py → detalle_para_reversion
                         (la verificación de stock usa productos_repository.stock_activo)

Tablas (BD actual: PostgreSQL/Neon vía db.py):
  productos       → catálogo del inventario (id, codigo, nombre, precio_unitario, stock…)
  ventas          → cabecera de cada venta (id, numero, usuario_id, total, metodo_pago, estado…)
  detalle_ventas  → ítems de cada venta (venta_id, producto_id, cantidad, subtotal_item…)
Relaciones:
  ventas.usuario_id / ventas.anulado_por → usuarios(id)
  detalle_ventas.venta_id    → ventas(id) ON DELETE CASCADE
  detalle_ventas.producto_id → productos(id)
"""
from src.repository.base_repository import fila_a_dict as _fila
from src.repository.base_repository import nueva_conexion


# ---- esquema -----------------------------------------------------------

def init_ventas() -> None:
    """Crea las tablas de ventas si no existen (idempotente, seguro en re-arranques)."""
    conn = nueva_conexion()
    cur  = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS productos (
            id              SERIAL PRIMARY KEY,
            codigo          TEXT UNIQUE NOT NULL,
            nombre          TEXT NOT NULL,
            descripcion     TEXT DEFAULT '',
            precio_unitario NUMERIC(10,2) NOT NULL CHECK (precio_unitario >= 0),
            stock           INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
            categoria       TEXT DEFAULT 'general',
            activo          BOOLEAN DEFAULT TRUE,
            creado_en       TIMESTAMPTZ DEFAULT NOW(),
            actualizado_en  TIMESTAMPTZ DEFAULT NOW()
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ventas (
            id          SERIAL PRIMARY KEY,
            numero      TEXT UNIQUE NOT NULL,
            usuario_id  INTEGER NOT NULL REFERENCES usuarios(id),
            fecha       TIMESTAMPTZ DEFAULT NOW(),
            estado      TEXT NOT NULL DEFAULT 'activa'
                            CHECK (estado IN ('activa', 'anulada')),
            subtotal    NUMERIC(10,2) NOT NULL DEFAULT 0,
            descuento   NUMERIC(10,2) NOT NULL DEFAULT 0,
            impuesto    NUMERIC(10,2) NOT NULL DEFAULT 0,
            total       NUMERIC(10,2) NOT NULL DEFAULT 0,
            metodo_pago TEXT NOT NULL,
            notas       TEXT DEFAULT '',
            anulado_en  TIMESTAMPTZ,
            anulado_por INTEGER REFERENCES usuarios(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS detalle_ventas (
            id              SERIAL PRIMARY KEY,
            venta_id        INTEGER NOT NULL REFERENCES ventas(id) ON DELETE CASCADE,
            producto_id     INTEGER NOT NULL REFERENCES productos(id),
            cantidad        INTEGER NOT NULL CHECK (cantidad > 0),
            precio_unitario NUMERIC(10,2) NOT NULL,
            descuento_item  NUMERIC(10,2) NOT NULL DEFAULT 0,
            subtotal_item   NUMERIC(10,2) NOT NULL
        )
    """)

    conn.close()


# ---- lectura -----------------------------------------------------------

def listar(cur, estado: str | None, limit: int, offset: int) -> list[dict]:
    """Ventas con datos básicos y cliente (RF-07), de la más reciente a la más antigua."""
    sql = """
        SELECT v.id, v.numero, v.fecha, v.estado,
               v.subtotal, v.descuento, v.impuesto, v.total,
               v.metodo_pago, v.notas, u.nombre AS cajero,
               vc.cliente_id, c.nombre AS cliente_nombre, vc.condicion_pago
        FROM ventas v
        JOIN usuarios u ON u.id = v.usuario_id
        LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
        LEFT JOIN clientes c ON c.id = vc.cliente_id
        WHERE 1=1
    """
    params: list = []
    if estado:
        sql += " AND v.estado = %s"
        params.append(estado)
    sql += " ORDER BY v.fecha DESC LIMIT %s OFFSET %s"
    params += [limit, offset]
    cur.execute(sql, params)
    return [_fila(r) for r in cur.fetchall()]


def obtener_cabecera(cur, venta_id: int) -> dict | None:
    cur.execute(
        """SELECT v.*, u.nombre AS cajero,
                  vc.cliente_id, c.nombre AS cliente_nombre, vc.condicion_pago
           FROM ventas v
           JOIN usuarios u ON u.id = v.usuario_id
           LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
           LEFT JOIN clientes c ON c.id = vc.cliente_id
           WHERE v.id = %s""",
        (venta_id,),
    )
    fila = cur.fetchone()
    return _fila(fila) if fila else None


def obtener_detalle(cur, venta_id: int) -> list[dict]:
    cur.execute(
        """SELECT dv.*,
                  p.nombre AS producto_nombre,
                  p.codigo AS producto_codigo
           FROM detalle_ventas dv
           JOIN productos p ON p.id = dv.producto_id
           WHERE dv.venta_id = %s
           ORDER BY dv.id""",
        (venta_id,),
    )
    return [_fila(r) for r in cur.fetchall()]


def detalle_para_reversion(cur, venta_id: int) -> list:
    cur.execute(
        "SELECT producto_id, cantidad FROM detalle_ventas WHERE venta_id = %s ORDER BY id",
        (venta_id,),
    )
    return cur.fetchall()


# ---- escritura ---------------------------------------------------------

def insertar_venta(cur, numero: str, usuario_id: int, totales: dict,
                   metodo_pago: str, notas: str) -> int:
    cur.execute(
        """INSERT INTO ventas
               (numero, usuario_id, subtotal, descuento, impuesto, total, metodo_pago, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (
            numero, usuario_id,
            totales["subtotal"], totales["descuento"],
            totales["impuesto"], totales["total"],
            metodo_pago, notas,
        ),
    )
    return cur.fetchone()["id"]


def insertar_detalle(cur, venta_id: int, item: dict, subtotal_item: float) -> None:
    cur.execute(
        """INSERT INTO detalle_ventas
               (venta_id, producto_id, cantidad, precio_unitario, descuento_item, subtotal_item)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (
            venta_id, item["producto_id"],
            item["cantidad"], item["precio_unitario"],
            item["descuento_item"], subtotal_item,
        ),
    )


def bloquear_venta(cur, venta_id: int):
    """Lee la venta con FOR UPDATE para evitar dobles anulaciones concurrentes."""
    cur.execute("SELECT id, estado, numero FROM ventas WHERE id = %s FOR UPDATE", (venta_id,))
    return cur.fetchone()


def marcar_anulada(cur, venta_id: int, usuario_id: int) -> None:
    cur.execute(
        """UPDATE ventas
           SET estado = 'anulada', anulado_en = NOW(), anulado_por = %s
           WHERE id = %s""",
        (usuario_id, venta_id),
    )
