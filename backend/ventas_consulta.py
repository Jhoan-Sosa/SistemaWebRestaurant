"""Consulta de ventas para RF-05.

Responsabilidad: leer datos de BD (ventas y detalle, con el cliente asociado
si lo hay — RF-07) y devolverlos como dicts serializables a JSON.
La serialización vive en serializacion_json; el catálogo de productos en
productos_consulta (Gestión de inventario).
"""
from serializacion_json import fila_a_dict as _fila


# ---- consultas de ventas ---------------------------------------------

def listar_ventas(
    cur,
    estado: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[dict]:
    """Lista ventas con datos básicos, ordenadas de más reciente a más antigua."""
    sql = """
        SELECT v.id, v.numero, v.fecha, v.estado,
               v.subtotal, v.descuento, v.impuesto, v.total,
               v.metodo_pago, v.notas, u.nombre AS cajero,
               vc.cliente_id, c.nombre AS cliente_nombre, vc.condicion_pago
        FROM ventas v
        JOIN usuarios u ON u.id = v.usuario_id
        LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
        LEFT JOIN clientes c ON c.id = vc.cliente_id
        WHERE 1=1
    """
    params: list = []
    if estado:
        sql += " AND v.estado = %s"
        params.append(estado)
    sql += " ORDER BY v.fecha DESC LIMIT %s OFFSET %s"
    params += [limit, offset]
    cur.execute(sql, params)
    return [_fila(r) for r in cur.fetchall()]


def obtener_venta(cur, venta_id: int) -> dict | None:
    """Devuelve la venta con su detalle completo, o None si no existe."""
    cur.execute(
        """SELECT v.*, u.nombre AS cajero,
                  vc.cliente_id, c.nombre AS cliente_nombre, vc.condicion_pago
           FROM ventas v
           JOIN usuarios u ON u.id = v.usuario_id
           LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
           LEFT JOIN clientes c ON c.id = vc.cliente_id
           WHERE v.id = %s""",
        (venta_id,),
    )
    fila = cur.fetchone()
    if not fila:
        return None
    venta = _fila(fila)

    cur.execute(
        """SELECT dv.*,
                  p.nombre AS producto_nombre,
                  p.codigo AS producto_codigo
           FROM detalle_ventas dv
           JOIN productos p ON p.id = dv.producto_id
           WHERE dv.venta_id = %s
           ORDER BY dv.id""",
        (venta_id,),
    )
    venta["detalle"] = [_fila(r) for r in cur.fetchall()]
    return venta

