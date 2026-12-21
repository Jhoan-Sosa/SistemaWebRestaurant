"""Consulta de proveedores.

Responsabilidad: listar proveedores (con búsqueda, inactivos y filtro de
deuda), obtener la ficha con su resumen (total comprado, saldo por pagar,
órdenes abiertas) y su historial de compras/recepciones.
El saldo por pagar se calcula con finanzas_cuentas_pagar (no se duplica).
"""
from finanzas_cuentas_pagar import SQL_SALDO_PROVEEDOR
from serializacion_json import fila_a_dict, filas_a_lista

_SELECT = f"""
    SELECT pr.id, pr.razon_social, pr.ruc, pr.contacto, pr.telefono, pr.email,
           pr.direccion, pr.dias_credito, pr.notas, pr.activo, pr.creado_en, pr.actualizado_en,
           {SQL_SALDO_PROVEEDOR.format(proveedor="pr.id")} AS saldo_por_pagar,
           (SELECT COUNT(*) FROM ordenes_compra oc
             WHERE oc.proveedor_id = pr.id AND oc.estado IN ('pendiente', 'parcial')) AS ordenes_abiertas
    FROM proveedores pr
"""


def listar_proveedores(cur, buscar: str | None = None, incluir_inactivos: bool = False,
                       solo_con_saldo: bool = False) -> list[dict]:
    sql = f"SELECT * FROM ({_SELECT}) t WHERE 1=1"
    params: list = []
    if not incluir_inactivos:
        sql += " AND t.activo = TRUE"
    if buscar:
        sql += " AND (t.razon_social ILIKE %s OR t.ruc ILIKE %s OR t.contacto ILIKE %s)"
        patron = f"%{buscar}%"
        params += [patron, patron, patron]
    if solo_con_saldo:
        sql += " AND t.saldo_por_pagar > 0"
    sql += " ORDER BY t.activo DESC, t.razon_social"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def obtener_proveedor(cur, proveedor_id: int) -> dict | None:
    cur.execute(_SELECT + " WHERE pr.id = %s", (proveedor_id,))
    fila = cur.fetchone()
    if not fila:
        return None
    proveedor = fila_a_dict(fila)
    cur.execute(
        """SELECT COUNT(*) AS compras, COALESCE(SUM(c.total), 0) AS total_comprado,
                  MAX(c.fecha) AS ultima_compra
           FROM recepciones_compra rc JOIN compras c ON c.id = rc.compra_id
           WHERE rc.proveedor_id = %s""",
        (proveedor_id,),
    )
    proveedor["resumen"] = fila_a_dict(cur.fetchone())
    return proveedor


def historial_proveedor(cur, proveedor_id: int, limit: int = 100) -> dict:
    """Órdenes de compra y compras/recepciones del proveedor (más recientes primero)."""
    cur.execute(
        """SELECT id, numero, fecha, fecha_entrega, estado, condicion_pago, total
           FROM ordenes_compra WHERE proveedor_id = %s
           ORDER BY fecha DESC, id DESC LIMIT %s""",
        (proveedor_id, limit),
    )
    ordenes = filas_a_lista(cur.fetchall())
    cur.execute(
        """SELECT c.id, c.numero, c.fecha, c.total, rc.condicion_pago, rc.fecha_vencimiento,
                  oc.numero AS orden_numero
           FROM recepciones_compra rc
           JOIN compras c ON c.id = rc.compra_id
           LEFT JOIN ordenes_compra oc ON oc.id = rc.orden_id
           WHERE rc.proveedor_id = %s
           ORDER BY c.fecha DESC, c.id DESC LIMIT %s""",
        (proveedor_id, limit),
    )
    return {"ordenes": ordenes, "compras": filas_a_lista(cur.fetchall())}
