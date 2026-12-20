"""Esquema de BD para RF-07: Gestión de clientes.

Responsabilidad: crear las tablas de clientes, su vínculo con ventas (RF-05)
y los pagos que reducen su saldo pendiente. NO modifica la tabla `ventas`:
el vínculo venta↔cliente vive en una tabla aparte.

Tablas creadas:
  - clientes        → datos de contacto (nombre, documento, teléfono, email…)
  - ventas_clientes → asocia una venta a un cliente + condición (contado/crédito)
  - pagos_clientes  → pagos/abonos aplicados a ventas a crédito

Relaciones:
  clientes.creado_por          → usuarios(id)
  ventas_clientes.venta_id     → ventas(id) ON DELETE CASCADE  (PK: 1 cliente por venta)
  ventas_clientes.cliente_id   → clientes(id)
  pagos_clientes.cliente_id    → clientes(id)
  pagos_clientes.venta_id      → ventas(id)
  pagos_clientes.usuario_id    → usuarios(id)

Saldo pendiente (calculado, no almacenado, para evitar inconsistencias):
  Σ (ventas.total − Σ pagos) de las ventas ACTIVAS a crédito del cliente.
"""
from db import nueva_conexion


def init_clientes() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id               SERIAL PRIMARY KEY,
            nombre           TEXT NOT NULL,
            tipo_documento   TEXT NOT NULL DEFAULT 'NINGUNO'
                                 CHECK (tipo_documento IN ('NINGUNO','DNI','RUC','CE','PASAPORTE')),
            numero_documento TEXT NOT NULL DEFAULT '',
            telefono         TEXT NOT NULL DEFAULT '',
            email            TEXT NOT NULL DEFAULT '',
            direccion        TEXT NOT NULL DEFAULT '',
            notas            TEXT NOT NULL DEFAULT '',
            activo           BOOLEAN NOT NULL DEFAULT TRUE,
            creado_por       INTEGER REFERENCES usuarios(id),
            creado_en        TIMESTAMPTZ DEFAULT NOW(),
            actualizado_en   TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    # Documento único sólo cuando se informa (permite varios clientes sin documento)
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_clientes_documento
        ON clientes (tipo_documento, numero_documento)
        WHERE numero_documento <> ''
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ventas_clientes (
            venta_id       INTEGER PRIMARY KEY REFERENCES ventas(id) ON DELETE CASCADE,
            cliente_id     INTEGER NOT NULL REFERENCES clientes(id),
            condicion_pago TEXT NOT NULL DEFAULT 'contado'
                               CHECK (condicion_pago IN ('contado', 'credito')),
            creado_en      TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_ventas_clientes_cliente
        ON ventas_clientes (cliente_id)
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pagos_clientes (
            id          SERIAL PRIMARY KEY,
            cliente_id  INTEGER NOT NULL REFERENCES clientes(id),
            venta_id    INTEGER NOT NULL REFERENCES ventas(id),
            monto       NUMERIC(10,2) NOT NULL CHECK (monto > 0),
            metodo_pago TEXT NOT NULL,
            tipo        TEXT NOT NULL DEFAULT 'abono' CHECK (tipo IN ('inicial', 'abono')),
            usuario_id  INTEGER REFERENCES usuarios(id),
            notas       TEXT NOT NULL DEFAULT '',
            fecha       TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_pagos_clientes_venta
        ON pagos_clientes (venta_id)
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_pagos_clientes_cliente
        ON pagos_clientes (cliente_id, fecha DESC)
    """)

    conn.close()
