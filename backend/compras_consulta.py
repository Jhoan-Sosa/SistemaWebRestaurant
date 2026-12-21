"""Consulta de compras (recepciones/compras directas) y órdenes de compra.

Responsabilidad: listar y obtener compras con su proveedor, orden de origen,
condición de pago y saldo por pagar; y listar/obtener órdenes de compra con
su avance de recepción. El saldo usa finanzas_cuentas_pagar (no se duplica).
"""
from finanzas_cuentas_pagar import SQL_PAGADO_COMPRA, SQL_SALDO_COMPRA
from serializacion_json import fila_a_dict, filas_a_lista

_SELECT_COMPRA = f"""
    SELECT c.id, c.numero, c.fecha, c.proveedor, c.total, c.notas,
           u.nombre AS usuario,
           (SELECT COUNT(*) FROM detalle_compras d WHERE d.compra_id = c.id) AS items,
           rc.proveedor_id, pr.razon_social AS proveedor_nombre,
           rc.orden_id, oc.numero AS orden_numero,
           COALESCE(rc.condicion_pago, 'contado') AS condicion_pago,
           rc.metodo_pago, rc.fecha_vencimiento,
           {SQL_PAGADO_COMPRA} AS pagado,
           COALESCE({SQL_SALDO_COMPRA}, 0) AS saldo
    FROM compras c
    JOIN usuarios u ON u.id = c.usuario_id
    LEFT JOIN recepciones_compra rc ON rc.compra_id = c.id
    LEFT JOIN proveedores pr ON pr.id = rc.proveedor_id
    LEFT JOIN ordenes_compra oc ON oc.id = rc.orden_id
"""


def listar_compras(cur, limit: int = 50, offset: int = 0, proveedor_id: int | None = None,
                   orden_id: int | None = None) -> list[dict]:
    sql = _SELECT_COMPRA + " WHERE 1=1"
    params: list = []
    if proveedor_id:
        sql += " AND rc.proveedor_id = %s"
        params.append(proveedor_id)
    if orden_id:
        sql += " AND rc.orden_id = %s"
        params.append(orden_id)
    sql += " ORDER BY c.fecha DESC, c.id DESC LIMIT %s OFFSET %s"
    cur.execute(sql, params + [limit, offset])
    return filas_a_lista(cur.fetchall())


def obtener_compra(cur, compra_id: int) -> dict | None:
    cur.execute(_SELECT_COMPRA + " WHERE c.id = %s", (compra_id,))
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


_SELECT_ORDEN = """
    SELECT oc.id, oc.numero, oc.fecha, oc.fecha_entrega, oc.estado, oc.condicion_pago,
           oc.total, oc.notas, oc.proveedor_id, pr.razon_social AS proveedor,
           u.nombre AS usuario, oc.cancelada_en, oc.motivo_cancelacion,
           (SELECT COALESCE(SUM(d.cantidad), 0) FROM detalle_ordenes_compra d WHERE d.orden_id = oc.id) AS unidades,
           (SELECT COALESCE(SUM(d.cantidad_recibida), 0) FROM detalle_ordenes_compra d WHERE d.orden_id = oc.id) AS unidades_recibidas
    FROM ordenes_compra oc
    JOIN proveedores pr ON pr.id = oc.proveedor_id
    JOIN usuarios u ON u.id = oc.usuario_id
"""


def listar_ordenes(cur, estado: str | None = None, proveedor_id: int | None = None,
                   limit: int = 100, offset: int = 0) -> list[dict]:
    sql = _SELECT_ORDEN + " WHERE 1=1"
    params: list = []
    if estado == "abiertas":
        sql += " AND oc.estado IN ('pendiente', 'parcial')"
    elif estado:
        sql += " AND oc.estado = %s"
        params.append(estado)
    if proveedor_id:
        sql += " AND oc.proveedor_id = %s"
        params.append(proveedor_id)
    sql += " ORDER BY oc.fecha DESC, oc.id DESC LIMIT %s OFFSET %s"
    cur.execute(sql, params + [limit, offset])
    return filas_a_lista(cur.fetchall())


def obtener_orden(cur, orden_id: int) -> dict | None:
    cur.execute(_SELECT_ORDEN + " WHERE oc.id = %s", (orden_id,))
    fila = cur.fetchone()
    if not fila:
        return None
    orden = fila_a_dict(fila)
    cur.execute(
        """SELECT d.id, d.producto_id, p.codigo AS producto_codigo, p.nombre AS producto_nombre,
                  p.activo AS producto_activo, d.cantidad, d.cantidad_recibida,
                  d.cantidad - d.cantidad_recibida AS pendiente, d.costo_unitario, d.subtotal
           FROM detalle_ordenes_compra d JOIN productos p ON p.id = d.producto_id
           WHERE d.orden_id = %s ORDER BY d.id""",
        (orden_id,),
    )
    orden["detalle"] = filas_a_lista(cur.fetchall())
    orden["recepciones"] = listar_compras(cur, limit=100, orden_id=orden_id)
    return orden
