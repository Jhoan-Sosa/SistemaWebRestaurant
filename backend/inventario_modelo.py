"""Esquema de BD para movimientos de inventario y parámetros de alertas.

Responsabilidad: crear las tablas que registran cada cambio de stock y la
configuración del umbral global de stock bajo.

Tablas creadas:
  - movimientos_inventario → kardex: una fila por cada entrada/salida de stock
  - inventario_parametros  → parámetros clave/valor (ej. umbral_stock_bajo)

Relaciones:
  movimientos_inventario.producto_id → productos(id)
  movimientos_inventario.usuario_id  → usuarios(id)
  movimientos_inventario.(referencia_tipo, referencia_id) → origen del movimiento
      ('venta' → ventas.id, 'compra' → compras.id; relación polimórfica lógica)

Debe ejecutarse DESPUÉS de ventas_modelo.init_ventas().
"""
from db import nueva_conexion

UMBRAL_STOCK_BAJO_DEFECTO = 5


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
