"""Esquema de base de datos para RF-05: Registro y gestión de ventas.

Responsabilidad: definir y crear las tablas productos, ventas y detalle_ventas.
Tablas creadas:
  - productos       → catálogo del inventario (id, codigo, nombre, precio_unitario, stock…)
  - ventas          → cabecera de cada venta (id, numero, usuario_id, total, metodo_pago, estado…)
  - detalle_ventas  → ítems de cada venta (venta_id, producto_id, cantidad, subtotal_item…)

Relaciones:
  ventas.usuario_id      → usuarios(id)
  ventas.anulado_por     → usuarios(id)
  detalle_ventas.venta_id   → ventas(id)  ON DELETE CASCADE
  detalle_ventas.producto_id → productos(id)

BD actual: PostgreSQL (Neon). Migración SQLite → Neon ya completada.
"""
from db import nueva_conexion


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
