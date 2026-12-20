"""Eliminación de clientes (baja lógica) — RF-07.

Responsabilidad: dar de baja un cliente (activo = FALSE) conservando su
historial de compras y pagos. No se permite dar de baja a un cliente con
saldo pendiente, para no perder deudas por cobrar.
"""
from decimal import Decimal

from clientes_saldo import resumen_saldo


def eliminar_cliente(db, cliente_id: int) -> dict:
    cur = db.cursor()
    cur.execute("SELECT nombre, activo FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
    fila = cur.fetchone()
    if not fila:
        raise LookupError("Cliente no encontrado.")
    if not fila["activo"]:
        raise ValueError("El cliente ya estaba dado de baja.")

    saldo = Decimal(str(resumen_saldo(cur, cliente_id)["saldo_pendiente"]))
    if saldo > 0:
        raise ValueError(
            f"No se puede dar de baja: el cliente tiene un saldo pendiente de S/ {saldo:.2f}."
        )

    cur.execute(
        "UPDATE clientes SET activo = FALSE, actualizado_en = NOW() WHERE id = %s",
        (cliente_id,),
    )
    db.commit()
    return {"id": cliente_id, "nombre": fila["nombre"]}


def reactivar_cliente(db, cliente_id: int) -> dict:
    cur = db.cursor()
    cur.execute(
        "UPDATE clientes SET activo = TRUE, actualizado_en = NOW() WHERE id = %s RETURNING nombre",
        (cliente_id,),
    )
    fila = cur.fetchone()
    if not fila:
        raise LookupError("Cliente no encontrado.")
    db.commit()
    return {"id": cliente_id, "nombre": fila["nombre"]}
