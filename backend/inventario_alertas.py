"""Alertas de stock bajo.

Responsabilidad: detectar productos activos cuyo stock está en o por debajo de
su umbral y gestionar el umbral global configurable.

Umbral efectivo de cada producto (de mayor a menor prioridad):
  1. productos_stock_minimo.stock_minimo (umbral propio del producto)
  2. ?umbral=N enviado en la consulta (sobrescribe el global sólo en esa consulta)
  3. inventario_parametros['umbral_stock_bajo'] (global, editable por API)

Regla: stock_bajo ⇔ stock <= umbral_efectivo.
"""
from inventario_modelo import UMBRAL_STOCK_BAJO_DEFECTO
from serializacion_json import filas_a_lista

CLAVE_UMBRAL = "umbral_stock_bajo"

# Expresión SQL reutilizable (alias p = productos, psm = productos_stock_minimo)
SQL_UMBRAL_EFECTIVO = "COALESCE(psm.stock_minimo, %s)"


def obtener_umbral_global(cur) -> int:
    cur.execute("SELECT valor FROM inventario_parametros WHERE clave = %s", (CLAVE_UMBRAL,))
    fila = cur.fetchone()
    try:
        return int(fila["valor"]) if fila else UMBRAL_STOCK_BAJO_DEFECTO
    except (TypeError, ValueError):
        return UMBRAL_STOCK_BAJO_DEFECTO


def actualizar_umbral_global(db, valor: int) -> int:
    cur = db.cursor()
    cur.execute(
        """INSERT INTO inventario_parametros (clave, valor) VALUES (%s, %s)
           ON CONFLICT (clave) DO UPDATE SET valor = EXCLUDED.valor""",
        (CLAVE_UMBRAL, str(valor)),
    )
    db.commit()
    return valor


def listar_stock_bajo(cur, umbral: int | None = None) -> dict:
    """Devuelve el umbral aplicado y los productos en alerta (los más críticos primero)."""
    umbral_base = umbral if umbral is not None else obtener_umbral_global(cur)
    cur.execute(
        f"""SELECT p.id, p.codigo, p.nombre, p.categoria, p.stock, p.precio_unitario,
                   {SQL_UMBRAL_EFECTIVO} AS umbral,
                   (psm.stock_minimo IS NOT NULL) AS umbral_propio
            FROM productos p
            LEFT JOIN productos_stock_minimo psm ON psm.producto_id = p.id
            WHERE p.activo = TRUE AND p.stock <= {SQL_UMBRAL_EFECTIVO}
            ORDER BY p.stock ASC, p.nombre""",
        (umbral_base, umbral_base),
    )
    productos = filas_a_lista(cur.fetchall())
    return {"umbral_global": umbral_base, "total": len(productos), "productos": productos}


def contar_stock_bajo(cur) -> int:
    umbral = obtener_umbral_global(cur)
    cur.execute(
        f"""SELECT COUNT(*) AS n FROM productos p
            LEFT JOIN productos_stock_minimo psm ON psm.producto_id = p.id
            WHERE p.activo = TRUE AND p.stock <= {SQL_UMBRAL_EFECTIVO}""",
        (umbral,),
    )
    return cur.fetchone()["n"]
