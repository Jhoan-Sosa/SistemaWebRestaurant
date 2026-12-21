"""Esquema de BD para la Gestión de proveedores.

Responsabilidad: crear la tabla de proveedores (datos de contacto y plazo de
crédito por defecto). Las órdenes de compra y recepciones que los referencian
se crean en compras_modelo.py.

Tabla creada:
  - proveedores → razón social, RUC (opcional, único si se informa), contacto,
                  teléfono, email, dirección, días de crédito, baja lógica.

Relaciones:
  proveedores.creado_por → usuarios(id)
  (ordenes_compra, recepciones_compra y pagos_proveedores → proveedores(id))
"""
from db import nueva_conexion


def init_proveedores() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id             SERIAL PRIMARY KEY,
            razon_social   TEXT NOT NULL,
            ruc            TEXT NOT NULL DEFAULT '',
            contacto       TEXT NOT NULL DEFAULT '',
            telefono       TEXT NOT NULL DEFAULT '',
            email          TEXT NOT NULL DEFAULT '',
            direccion      TEXT NOT NULL DEFAULT '',
            dias_credito   INTEGER NOT NULL DEFAULT 0 CHECK (dias_credito BETWEEN 0 AND 365),
            notas          TEXT NOT NULL DEFAULT '',
            activo         BOOLEAN NOT NULL DEFAULT TRUE,
            creado_por     INTEGER REFERENCES usuarios(id),
            creado_en      TIMESTAMPTZ DEFAULT NOW(),
            actualizado_en TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    # El RUC es opcional, pero si se registra no puede repetirse
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_proveedores_ruc
        ON proveedores (ruc) WHERE ruc <> ''
    """)

    conn.close()
