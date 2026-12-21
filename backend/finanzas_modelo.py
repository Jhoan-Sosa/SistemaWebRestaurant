"""Esquema de BD para RF-09: Módulo de finanzas.

Responsabilidad: crear las tablas propias de finanzas. Los ingresos por
ventas, los cobros a clientes y los egresos por compras NO se copian aquí: se
leen de sus tablas de origen (ventas, pagos_clientes, compras,
pagos_proveedores), así finanzas nunca se desincroniza de ventas y compras.

Tablas creadas:
  - pagos_proveedores       → pagos/abonos a compras a crédito (cuentas por pagar)
  - movimientos_financieros → ingresos y egresos manuales (alquiler, sueldos,
                              servicios, aportes…), con anulación lógica
  - cajas_diarias           → apertura y cierre de caja por día (arqueo de efectivo)

Relaciones:
  pagos_proveedores.compra_id          → compras(id)
  pagos_proveedores.proveedor_id       → proveedores(id)
  pagos_proveedores.usuario_id         → usuarios(id)
  movimientos_financieros.usuario_id   → usuarios(id)
  movimientos_financieros.anulado_por  → usuarios(id)
  cajas_diarias.abierta_por / cerrada_por → usuarios(id)
"""
from db import nueva_conexion

TIPOS_MOVIMIENTO = ("ingreso", "egreso")

CATEGORIAS = {
    "ingreso": ("aporte_capital", "prestamo_recibido", "propinas", "servicios_extra", "otros_ingresos"),
    "egreso": ("alquiler", "servicios_basicos", "sueldos", "impuestos", "mantenimiento",
               "transporte", "marketing", "insumos_menores", "otros_egresos"),
}


def init_finanzas() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pagos_proveedores (
            id           SERIAL PRIMARY KEY,
            compra_id    INTEGER NOT NULL REFERENCES compras(id),
            proveedor_id INTEGER REFERENCES proveedores(id),
            monto        NUMERIC(12,2) NOT NULL CHECK (monto > 0),
            metodo_pago  TEXT NOT NULL,
            usuario_id   INTEGER REFERENCES usuarios(id),
            notas        TEXT NOT NULL DEFAULT '',
            fecha        TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pagos_proveedores_compra ON pagos_proveedores (compra_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pagos_proveedores_proveedor ON pagos_proveedores (proveedor_id)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_financieros (
            id               SERIAL PRIMARY KEY,
            tipo             TEXT NOT NULL CHECK (tipo IN ('ingreso', 'egreso')),
            categoria        TEXT NOT NULL,
            concepto         TEXT NOT NULL,
            monto            NUMERIC(12,2) NOT NULL CHECK (monto > 0),
            metodo_pago      TEXT NOT NULL,
            fecha            DATE NOT NULL,
            usuario_id       INTEGER REFERENCES usuarios(id),
            notas            TEXT NOT NULL DEFAULT '',
            anulado          BOOLEAN NOT NULL DEFAULT FALSE,
            anulado_en       TIMESTAMPTZ,
            anulado_por      INTEGER REFERENCES usuarios(id),
            motivo_anulacion TEXT NOT NULL DEFAULT '',
            creado_en        TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_movimientos_financieros_fecha ON movimientos_financieros (fecha)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cajas_diarias (
            id             SERIAL PRIMARY KEY,
            fecha          DATE UNIQUE NOT NULL,
            monto_apertura NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (monto_apertura >= 0),
            estado         TEXT NOT NULL DEFAULT 'abierta' CHECK (estado IN ('abierta', 'cerrada')),
            abierta_por    INTEGER REFERENCES usuarios(id),
            abierta_en     TIMESTAMPTZ DEFAULT NOW(),
            notas_apertura TEXT NOT NULL DEFAULT '',
            monto_esperado NUMERIC(12,2),
            monto_contado  NUMERIC(12,2),
            diferencia     NUMERIC(12,2),
            cerrada_por    INTEGER REFERENCES usuarios(id),
            cerrada_en     TIMESTAMPTZ,
            notas_cierre   TEXT NOT NULL DEFAULT ''
        )
    """)

    conn.close()
