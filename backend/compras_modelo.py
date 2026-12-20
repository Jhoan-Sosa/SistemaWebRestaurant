"""Esquema de BD para el registro de compras (entradas de mercadería).

Responsabilidad: crear las tablas mínimas para que una compra genere entradas
automáticas de inventario. La gestión completa de proveedores sigue pendiente
(el módulo 'compras' del menú continúa como "próximamente").

Tablas creadas:
  - compras         → cabecera de la compra (numero, proveedor, total, usuario…)
  - detalle_compras → ítems comprados (producto, cantidad, costo unitario)

Relaciones:
  compras.usuario_id          → usuarios(id)
  detalle_compras.compra_id   → compras(id) ON DELETE CASCADE
  detalle_compras.producto_id → productos(id)
"""
from db import nueva_conexion


def init_compras() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS compras (
            id         SERIAL PRIMARY KEY,
            numero     TEXT UNIQUE NOT NULL,
            usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
            proveedor  TEXT NOT NULL DEFAULT '',
            fecha      TIMESTAMPTZ DEFAULT NOW(),
            total      NUMERIC(10,2) NOT NULL DEFAULT 0,
            notas      TEXT DEFAULT ''
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS detalle_compras (
            id             SERIAL PRIMARY KEY,
            compra_id      INTEGER NOT NULL REFERENCES compras(id) ON DELETE CASCADE,
            producto_id    INTEGER NOT NULL REFERENCES productos(id),
            cantidad       INTEGER NOT NULL CHECK (cantidad > 0),
            costo_unitario NUMERIC(10,2) NOT NULL CHECK (costo_unitario >= 0),
            subtotal       NUMERIC(10,2) NOT NULL
        )
    """)

    conn.close()
