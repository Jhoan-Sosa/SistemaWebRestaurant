"""Lógica de negocio de proveedores.

Trasladado desde proveedores_consulta.py, proveedores_registro.py,
proveedores_eliminacion.py y proveedores_compras.obtener_proveedor_para_compra.

Reglas:
  - Edición: se valida el estado final combinado (actual + cambios).
  - RUC opcional pero único: el duplicado se traduce a un mensaje claro.
  - Baja lógica sólo sin deuda por pagar ni órdenes de compra abiertas.
  - Para comprar/ordenar, el proveedor debe existir (y estar activo, salvo en
    la recepción de una orden ya emitida).
"""
from src.repository import proveedores_repository as repo
from src.repository.base_repository import ErrorDuplicado, cursor, transaccion
from src.schemas.proveedor_schema import validar_proveedor
from src.services.finanzas_service import saldo_proveedor


# ---- consultas ----------------------------------------------------------

def listar_proveedores(buscar: str | None = None, incluir_inactivos: bool = False,
                       solo_con_saldo: bool = False) -> list[dict]:
    return repo.listar(cursor(), buscar, incluir_inactivos, solo_con_saldo)


def obtener_proveedor(proveedor_id: int) -> dict | None:
    """Ficha con saldo por pagar, órdenes abiertas y resumen de compras."""
    cur = cursor()
    proveedor = repo.obtener(cur, proveedor_id)
    if proveedor:
        proveedor["resumen"] = repo.resumen_compras(cur, proveedor_id)
    return proveedor


def historial_proveedor(proveedor_id: int, limit: int = 100) -> dict:
    """Órdenes de compra y compras/recepciones del proveedor (más recientes primero)."""
    cur = cursor()
    return {"ordenes": repo.historial_ordenes(cur, proveedor_id, limit),
            "compras": repo.historial_compras(cur, proveedor_id, limit)}


def obtener_proveedor_para_compra(cur, proveedor_id: int, exigir_activo: bool = True) -> dict:
    """Dentro de la transacción de compras. ValueError si no existe o está de baja."""
    prov = repo.para_compra(cur, proveedor_id)
    if not prov:
        raise ValueError("El proveedor seleccionado no existe.")
    if exigir_activo and not prov["activo"]:
        raise ValueError(f"El proveedor '{prov['razon_social']}' está dado de baja.")
    return prov


# ---- alta, edición, baja ------------------------------------------------

def crear_proveedor(usuario_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        try:
            proveedor_id = repo.insertar(cur, usuario_id, datos)
        except ErrorDuplicado:
            raise ValueError(f"Ya existe un proveedor con RUC {datos['ruc']}.")
    return {"id": proveedor_id}


def actualizar_proveedor(proveedor_id: int, data: dict) -> dict | None:
    with transaccion() as cur:
        actual = repo.bloquear_para_edicion(cur, proveedor_id)
        if not actual:
            raise LookupError("Proveedor no encontrado.")
        if not actual["activo"]:
            raise ValueError("El proveedor está dado de baja; no se puede editar.")

        error, datos = validar_proveedor(data, actual=dict(actual))
        if error:
            raise ValueError(error)
        try:
            repo.actualizar(cur, proveedor_id, datos)
        except ErrorDuplicado:
            raise ValueError(f"Ya existe un proveedor con RUC {datos['ruc']}.")
    return obtener_proveedor(proveedor_id)


def eliminar_proveedor(proveedor_id: int) -> dict:
    with transaccion() as cur:
        fila = repo.bloquear_estado(cur, proveedor_id)
        if not fila:
            raise LookupError("Proveedor no encontrado.")
        if not fila["activo"]:
            raise ValueError("El proveedor ya estaba dado de baja.")

        saldo = saldo_proveedor(cur, proveedor_id)
        if saldo > 0:
            raise ValueError(f"No se puede dar de baja: hay S/ {saldo:.2f} por pagar a este proveedor.")
        abiertas = repo.contar_ordenes_abiertas(cur, proveedor_id)
        if abiertas:
            raise ValueError(f"No se puede dar de baja: tiene {abiertas} orden(es) de compra abiertas. "
                             "Recíbelas o cancélalas primero.")
        repo.dar_de_baja(cur, proveedor_id)
    return {"id": proveedor_id, "razon_social": fila["razon_social"]}


def reactivar_proveedor(proveedor_id: int) -> dict:
    with transaccion() as cur:
        fila = repo.reactivar(cur, proveedor_id)
        if not fila:
            raise LookupError("Proveedor no encontrado.")
    return {"id": proveedor_id, "razon_social": fila["razon_social"]}
