"""Consulta de compras registradas.

Responsabilidad: listar compras y obtener una compra con su detalle.
"""
from serializacion_json import fila_a_dict, filas_a_lista


def listar_compras(cur, limit: int = 50, offset: int = 0) -> list[dict]:
    cur.execute(
        """SELECT c.id, c.numero, c.fecha, c.proveedor, c.total, c.notas,
                  u.nombre AS usuario,
                  (SELECT COUNT(*) FROM detalle_compras d WHERE d.compra_id = c.id) AS items
           FROM compras c
           JOIN usuarios u ON u.id = c.usuario_id
           ORDER BY c.fecha DESC, c.id DESC
           LIMIT %s OFFSET %s""",
        (limit, offset),
    )
    return filas_a_lista(cur.fetchall())


def obtener_compra(cur, compra_id: int) -> dict | None:
    cur.execute(
        """SELECT c.*, u.nombre AS usuario FROM compras c
           JOIN usuarios u ON u.id = c.usuario_id WHERE c.id = %s""",
        (compra_id,),
    )
    fila = cur.fetchone()
    if not fila:
        return None
    compra = fila_a_dict(fila)
    cur.execute(
        """SELECT d.*, p.nombre AS producto_nombre, p.codigo AS producto_codigo
           FROM detalle_compras d JOIN productos p ON p.id = d.producto_id
           WHERE d.compra_id = %s ORDER BY d.id""",
        (compra_id,),
    )
    compra["detalle"] = filas_a_lista(cur.fetchall())
    return compra
