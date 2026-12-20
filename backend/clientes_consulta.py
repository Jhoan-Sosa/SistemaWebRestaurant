"""Consulta de clientes e historial de compras (RF-07).

Responsabilidad: listar/buscar clientes (con su saldo pendiente calculado),
obtener un cliente y su historial de compras (ventas asociadas).
"""
from clientes_saldo import SQL_PAGADO_VENTA, SQL_SALDO_CLIENTE
from serializacion_json import fila_a_dict, filas_a_lista

_SELECT_CLIENTE = f"""
    SELECT c.id, c.nombre, c.tipo_documento, c.numero_documento, c.telefono,
           c.email, c.direccion, c.notas, c.activo, c.creado_en, c.actualizado_en,
           {SQL_SALDO_CLIENTE.format(cliente="c.id")} AS saldo_pendiente,
           (SELECT COUNT(*) FROM ventas_clientes vc2 JOIN ventas v2 ON v2.id = vc2.venta_id
             WHERE vc2.cliente_id = c.id AND v2.estado = 'activa') AS compras
    FROM clientes c
"""


def listar_clientes(cur, buscar: str | None = None, incluir_inactivos: bool = False,
                    solo_con_saldo: bool = False) -> list[dict]:
    sql = f"SELECT * FROM ({_SELECT_CLIENTE}) t WHERE 1=1"
    params: list = []
    if not incluir_inactivos:
        sql += " AND t.activo = TRUE"
    if buscar:
        patron = f"%{buscar}%"
        sql += (" AND (t.nombre ILIKE %s OR t.numero_documento ILIKE %s"
                " OR t.telefono ILIKE %s OR t.email ILIKE %s)")
        params += [patron] * 4
    if solo_con_saldo:
        sql += " AND t.saldo_pendiente > 0"
    sql += " ORDER BY t.activo DESC, t.nombre"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def obtener_cliente(cur, cliente_id: int) -> dict | None:
    cur.execute(_SELECT_CLIENTE + " WHERE c.id = %s", (cliente_id,))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def historial_compras(cur, cliente_id: int, limit: int = 100, offset: int = 0) -> list[dict]:
    """Ventas del cliente (activas y anuladas) con pagado y saldo de cada una."""
    cur.execute(
        f"""SELECT v.id, v.numero, v.fecha, v.estado, v.total, v.metodo_pago,
                   vc.condicion_pago,
                   CASE WHEN vc.condicion_pago = 'contado' THEN v.total
                        ELSE {SQL_PAGADO_VENTA} END AS pagado,
                   CASE WHEN vc.condicion_pago = 'credito' AND v.estado = 'activa'
                        THEN v.total - {SQL_PAGADO_VENTA} ELSE 0 END AS saldo,
                   (SELECT COALESCE(SUM(dv.cantidad), 0) FROM detalle_ventas dv
                     WHERE dv.venta_id = v.id) AS unidades,
                   u.nombre AS cajero
            FROM ventas_clientes vc
            JOIN ventas v ON v.id = vc.venta_id
            JOIN usuarios u ON u.id = v.usuario_id
            WHERE vc.cliente_id = %s
            ORDER BY v.fecha DESC, v.id DESC
            LIMIT %s OFFSET %s""",
        (cliente_id, limit, offset),
    )
    return filas_a_lista(cur.fetchall())


def resumen_historial(cur, cliente_id: int) -> dict:
    cur.execute(
        """SELECT COUNT(*) AS compras, COALESCE(SUM(v.total), 0) AS total_comprado,
                  MAX(v.fecha) AS ultima_compra
           FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
           WHERE vc.cliente_id = %s AND v.estado = 'activa'""",
        (cliente_id,),
    )
    return fila_a_dict(cur.fetchone())
