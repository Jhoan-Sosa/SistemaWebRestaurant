"""Esquema de BD para productos y categorías (Gestión de inventario).

Responsabilidad: crear las tablas complementarias del catálogo SIN modificar
la tabla `productos` existente (creada por ventas_modelo.init_ventas, RF-05).

Tablas creadas:
  - categorias             → catálogo de categorías válidas (id, nombre único…)
  - productos_stock_minimo → umbral de stock bajo por producto (opcional)

Relaciones:
  productos.categoria (TEXT)            ↔ categorias.nombre   (relación lógica,
      validada en la capa de aplicación; no se altera `productos` para añadir FK)
  productos_stock_minimo.producto_id    → productos(id) ON DELETE CASCADE

Debe ejecutarse DESPUÉS de ventas_modelo.init_ventas() (necesita `productos`).
"""
from db import nueva_conexion

CATEGORIA_POR_DEFECTO = "general"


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
