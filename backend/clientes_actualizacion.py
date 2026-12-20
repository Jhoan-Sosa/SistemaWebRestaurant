"""Actualización de datos de clientes (RF-07).

Responsabilidad: editar los datos de contacto de un cliente. Valida el
resultado final combinando los datos actuales con los recibidos, para que una
edición parcial no deje al cliente sin teléfono ni email.
"""
import psycopg2

from clientes_validaciones import CAMPOS_CLIENTE, validar_cliente


def actualizar_cliente(db, cliente_id: int, data: dict) -> None:
    cur = db.cursor()
    cur.execute(
        f"SELECT activo, {', '.join(CAMPOS_CLIENTE)} FROM clientes WHERE id = %s FOR UPDATE",
        (cliente_id,),
    )
    actual = cur.fetchone()
    if not actual:
        raise LookupError("Cliente no encontrado.")
    if not actual["activo"]:
        raise ValueError("El cliente está dado de baja; no se puede editar.")

    error, datos = validar_cliente(data, actual=dict(actual))
    if error:
        raise ValueError(error)

    asignaciones = ", ".join(f"{c} = %s" for c in CAMPOS_CLIENTE)
    try:
        cur.execute(
            f"UPDATE clientes SET {asignaciones}, actualizado_en = NOW() WHERE id = %s",
            [datos[c] for c in CAMPOS_CLIENTE] + [cliente_id],
        )
    except psycopg2.errors.UniqueViolation:
        db.rollback()
        raise ValueError(
            f"Ya existe otro cliente con {datos['tipo_documento']} {datos['numero_documento']}."
        )
    db.commit()
