"""Esquema de BD para Compras: órdenes de compra, recepción de mercancía y compras.

Responsabilidad: crear las tablas del ciclo de compra. Todas son aditivas
(CREATE TABLE IF NOT EXISTS); las tablas compras y detalle_compras ya existían
y NO se alteran.

Ciclo: orden de compra → recepción(es) de mercancía → entrada de inventario.
Cada recepción se registra como una fila de `compras` (documento de ingreso de
mercadería) con su `detalle_compras`; así la entrada de stock reutiliza el
mismo camino que las compras directas.

Tablas:
  - compras                 → (existente) documento de ingreso de mercadería
  - detalle_compras         → (existente) ítems ingresados (producto, cantidad, costo)
  - ordenes_compra          → cabecera de la orden (proveedor, estado, condición de pago)
  - detalle_ordenes_compra  → ítems pedidos y cantidad ya recibida
  - recepciones_compra      → vínculo 1:1 de una compra con su proveedor/orden y su
                              condición de pago (contado/crédito → cuentas por pagar)

Relaciones:
  compras.usuario_id                  → usuarios(id)
  detalle_compras.compra_id           → compras(id) ON DELETE CASCADE
  detalle_compras.producto_id         → productos(id)
  ordenes_compra.proveedor_id         → proveedores(id)
  ordenes_compra.usuario_id           → usuarios(id)
  ordenes_compra.cancelada_por        → usuarios(id)
  detalle_ordenes_compra.orden_id     → ordenes_compra(id) ON DELETE CASCADE
  detalle_ordenes_compra.producto_id  → productos(id)
  recepciones_compra.compra_id (PK)   → compras(id) ON DELETE CASCADE
  recepciones_compra.orden_id         → ordenes_compra(id)   (NULL = compra directa)
  recepciones_compra.proveedor_id     → proveedores(id)      (NULL = sin proveedor registrado)

Compras antiguas sin fila en recepciones_compra se tratan como compras al
contado y pagadas (comportamiento anterior).
"""
from db import nueva_conexion

ESTADOS_ORDEN = ("pendiente", "parcial", "recibida", "cancelada")
ESTADOS_ORDEN_ABIERTA = ("pendiente", "parcial")
CONDICIONES_PAGO = ("contado", "credito")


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

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_compra (
            id                 SERIAL PRIMARY KEY,
            numero             TEXT UNIQUE NOT NULL,
            proveedor_id       INTEGER NOT NULL REFERENCES proveedores(id),
            usuario_id         INTEGER NOT NULL REFERENCES usuarios(id),
            fecha              TIMESTAMPTZ DEFAULT NOW(),
            fecha_entrega      DATE,
            estado             TEXT NOT NULL DEFAULT 'pendiente'
                                   CHECK (estado IN ('pendiente', 'parcial', 'recibida', 'cancelada')),
            condicion_pago     TEXT NOT NULL DEFAULT 'contado'
                                   CHECK (condicion_pago IN ('contado', 'credito')),
            total              NUMERIC(12,2) NOT NULL DEFAULT 0,
            notas              TEXT NOT NULL DEFAULT '',
            actualizado_en     TIMESTAMPTZ DEFAULT NOW(),
            cancelada_en       TIMESTAMPTZ,
            cancelada_por      INTEGER REFERENCES usuarios(id),
            motivo_cancelacion TEXT NOT NULL DEFAULT ''
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ordenes_compra_proveedor ON ordenes_compra (proveedor_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ordenes_compra_estado ON ordenes_compra (estado)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS detalle_ordenes_compra (
            id                SERIAL PRIMARY KEY,
            orden_id          INTEGER NOT NULL REFERENCES ordenes_compra(id) ON DELETE CASCADE,
            producto_id       INTEGER NOT NULL REFERENCES productos(id),
            cantidad          INTEGER NOT NULL CHECK (cantidad > 0),
            cantidad_recibida INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_recibida >= 0),
            costo_unitario    NUMERIC(10,2) NOT NULL CHECK (costo_unitario >= 0),
            subtotal          NUMERIC(12,2) NOT NULL,
            UNIQUE (orden_id, producto_id),
            CHECK (cantidad_recibida <= cantidad)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS recepciones_compra (
            compra_id         INTEGER PRIMARY KEY REFERENCES compras(id) ON DELETE CASCADE,
            orden_id          INTEGER REFERENCES ordenes_compra(id),
            proveedor_id      INTEGER REFERENCES proveedores(id),
            condicion_pago    TEXT NOT NULL DEFAULT 'contado'
                                  CHECK (condicion_pago IN ('contado', 'credito')),
            metodo_pago       TEXT,
            fecha_vencimiento DATE,
            creado_en         TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_recepciones_compra_orden ON recepciones_compra (orden_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_recepciones_compra_proveedor ON recepciones_compra (proveedor_id)")

    conn.close()
