"""Baja lógica y reactivación de proveedores.

Responsabilidad: dar de baja un proveedor (activo = FALSE) conservando sus
órdenes, compras y pagos. No se permite si tiene deuda por pagar o órdenes de
compra abiertas (pendientes o parciales), para no perder obligaciones.
"""
from finanzas_cuentas_pagar import saldo_proveedor


def eliminar_proveedor(db, proveedor_id: int) -> dict:
    cur = db.cursor()
    cur.execute("SELECT razon_social, activo FROM proveedores WHERE id = %s FOR UPDATE",
                (proveedor_id,))
    fila = cur.fetchone()
    if not fila:
        raise LookupError("Proveedor no encontrado.")
    if not fila["activo"]:
        raise ValueError("El proveedor ya estaba dado de baja.")

    saldo = saldo_proveedor(cur, proveedor_id)
    if saldo > 0:
        raise ValueError(f"No se puede dar de baja: hay S/ {saldo:.2f} por pagar a este proveedor.")
    cur.execute(
        """SELECT COUNT(*) AS n FROM ordenes_compra
           WHERE proveedor_id = %s AND estado IN ('pendiente', 'parcial')""",
        (proveedor_id,),
    )
    abiertas = cur.fetchone()["n"]
    if abiertas:
        raise ValueError(f"No se puede dar de baja: tiene {abiertas} orden(es) de compra abiertas. "
                         "Recíbelas o cancélalas primero.")

    cur.execute("UPDATE proveedores SET activo = FALSE, actualizado_en = NOW() WHERE id = %s",
                (proveedor_id,))
    db.commit()
    return {"id": proveedor_id, "razon_social": fila["razon_social"]}


def reactivar_proveedor(db, proveedor_id: int) -> dict:
    cur = db.cursor()
    cur.execute(
        """UPDATE proveedores SET activo = TRUE, actualizado_en = NOW()
           WHERE id = %s RETURNING razon_social""",
        (proveedor_id,),
    )
    fila = cur.fetchone()
    if not fila:
        raise LookupError("Proveedor no encontrado.")
    db.commit()
    return {"id": proveedor_id, "razon_social": fila["razon_social"]}
