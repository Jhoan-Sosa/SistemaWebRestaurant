"""Consulta de productos (Gestión de inventario).

Responsabilidad: leer productos con su umbral de stock efectivo y la marca
`stock_bajo`. También provee listar_productos_activos(), que usa el punto de
venta (RF-05) y conserva los mismos campos que antes.
"""
from inventario_alertas import SQL_UMBRAL_EFECTIVO, obtener_umbral_global
from serializacion_json import fila_a_dict, filas_a_lista

_SELECT_PRODUCTO = f"""
    SELECT p.id, p.codigo, p.nombre, p.descripcion, p.precio_unitario, p.stock,
           p.categoria, p.activo, p.creado_en, p.actualizado_en,
           psm.stock_minimo,
           {SQL_UMBRAL_EFECTIVO} AS umbral,
           (p.stock <= {SQL_UMBRAL_EFECTIVO}) AS stock_bajo
    FROM productos p
    LEFT JOIN productos_stock_minimo psm ON psm.producto_id = p.id
"""


def listar_productos(cur, buscar: str | None = None, categoria: str | None = None,
                     incluir_inactivos: bool = False, solo_stock_bajo: bool = False) -> list[dict]:
    umbral = obtener_umbral_global(cur)
    sql = _SELECT_PRODUCTO + " WHERE 1=1"
    params: list = [umbral, umbral]
    if not incluir_inactivos:
        sql += " AND p.activo = TRUE"
    if buscar:
        sql += " AND (p.nombre ILIKE %s OR p.codigo ILIKE %s)"
        patron = f"%{buscar}%"
        params += [patron, patron]
    if categoria:
        sql += " AND p.categoria = %s"
        params.append(categoria)
    if solo_stock_bajo:
        sql += f" AND p.stock <= {SQL_UMBRAL_EFECTIVO}"
        params.append(umbral)
    sql += " ORDER BY p.activo DESC, p.nombre"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def listar_productos_activos(cur) -> list[dict]:
    """Catálogo activo para el punto de venta (compatibilidad con RF-05)."""
    return listar_productos(cur)


def obtener_producto(cur, producto_id: int) -> dict | None:
    umbral = obtener_umbral_global(cur)
    cur.execute(_SELECT_PRODUCTO + " WHERE p.id = %s", (umbral, umbral, producto_id))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None
