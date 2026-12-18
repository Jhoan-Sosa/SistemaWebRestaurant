"""Consulta de ventas y productos para RF-05.

Responsabilidad: leer datos de BD (ventas, detalle, productos) y devolverlos
como listas/dicts serializables a JSON (convierte Decimal y datetime).
"""
from datetime import datetime
from decimal import Decimal


# ---- serialización ---------------------------------------------------

def _ser(val):
    """Convierte tipos no serializables por json.dumps."""
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, Decimal):
        return float(val)
    return val


def _fila(row) -> dict:
    return {k: _ser(v) for k, v in dict(row).items()}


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
               v.metodo_pago, v.notas, u.nombre AS cajero
        FROM ventas v
        JOIN usuarios u ON u.id = v.usuario_id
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
        """SELECT v.*, u.nombre AS cajero
           FROM ventas v
           JOIN usuarios u ON u.id = v.usuario_id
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


# ---- consultas de productos ------------------------------------------

def listar_productos_activos(cur) -> list[dict]:
    """Lista todos los productos activos del catálogo, ordenados por nombre."""
    cur.execute(
        """SELECT id, codigo, nombre, descripcion,
                  precio_unitario, stock, categoria
           FROM productos
           WHERE activo = TRUE
           ORDER BY nombre""",
    )
    return [_fila(r) for r in cur.fetchall()]
