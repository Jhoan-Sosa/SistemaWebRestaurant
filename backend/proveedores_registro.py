"""Registro y edición de proveedores.

Responsabilidad: insertar un proveedor validado y actualizar sus datos
(validando el estado final combinado). Traduce el RUC duplicado a un mensaje
claro.
"""
import psycopg2

from proveedores_validaciones import CAMPOS_PROVEEDOR, validar_proveedor


def _ruc_duplicado(db, ruc: str):
    db.rollback()
    return ValueError(f"Ya existe un proveedor con RUC {ruc}.")


def crear_proveedor(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()
    columnas = ", ".join(CAMPOS_PROVEEDOR)
    marcas = ", ".join(["%s"] * len(CAMPOS_PROVEEDOR))
    try:
        cur.execute(
            f"INSERT INTO proveedores ({columnas}, creado_por) VALUES ({marcas}, %s) RETURNING id",
            [datos[c] for c in CAMPOS_PROVEEDOR] + [usuario_id],
        )
    except psycopg2.errors.UniqueViolation:
        raise _ruc_duplicado(db, datos["ruc"])
    proveedor_id = cur.fetchone()["id"]
    db.commit()
    return {"id": proveedor_id}


def actualizar_proveedor(db, proveedor_id: int, data: dict) -> None:
    cur = db.cursor()
    cur.execute(
        f"SELECT activo, {', '.join(CAMPOS_PROVEEDOR)} FROM proveedores WHERE id = %s FOR UPDATE",
        (proveedor_id,),
    )
    actual = cur.fetchone()
    if not actual:
        raise LookupError("Proveedor no encontrado.")
    if not actual["activo"]:
        raise ValueError("El proveedor está dado de baja; no se puede editar.")

    error, datos = validar_proveedor(data, actual=dict(actual))
    if error:
        raise ValueError(error)

    asignaciones = ", ".join(f"{c} = %s" for c in CAMPOS_PROVEEDOR)
    try:
        cur.execute(
            f"UPDATE proveedores SET {asignaciones}, actualizado_en = NOW() WHERE id = %s",
            [datos[c] for c in CAMPOS_PROVEEDOR] + [proveedor_id],
        )
    except psycopg2.errors.UniqueViolation:
        raise _ruc_duplicado(db, datos["ruc"])
    db.commit()
