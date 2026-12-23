"""Lógica de negocio de compras: compras directas, órdenes de compra y recepciones.

Trasladado desde compras_actualizacion_inventario.py, compras_registro.py,
compras_orden.py, compras_recepcion.py, compras_consulta.py y
proveedores_compras.vincular_compra_proveedor.

Reglas:
  - _ingresar_mercaderia es el ÚNICO punto que convierte una compra en stock:
    inserta compra + detalle y una ENTRADA de inventario por ítem (motivo
    'compra', vía inventario_service; no se duplica la lógica de kardex).
  - Condición de pago de una compra/recepción:
      contado → egreso inmediato (método de pago; cuenta para la caja si es efectivo)
      credito → cuenta por pagar con vencimiento (por defecto hoy + días de
                crédito del proveedor); exige proveedor registrado.
  - Una orden NO mueve stock; el inventario cambia al recibir la mercancía.
  - Proveedor y productos deben estar activos para comprar u ordenar.
  - Sólo se edita una orden 'pendiente'; se cancela una 'pendiente' o 'parcial'
    (lo ya recibido se conserva).
  - Recepción: bloquea la orden (FOR UPDATE) para que dos recepciones
    simultáneas no superen lo pedido; la orden pasa a 'parcial' o 'recibida'.
Compatibilidad: el formato antiguo {proveedor, notas, items} sigue funcionando
(compra al contado, proveedor como texto libre).
"""
import secrets
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from src.repository import compras_repository as repo
from src.repository import productos_repository
from src.repository.base_repository import cursor, transaccion
from src.repository.fechas_repository import hoy_local
from src.schemas.compra_schema import ESTADOS_ORDEN_ABIERTA
from src.schemas.inventario_schema import MOTIVO_COMPRA
from src.services.inventario_service import registrar_entrada
from src.services.proveedores_service import obtener_proveedor_para_compra


# ---- utilidades de cálculo ----------------------------------------------

def _generar_numero(prefijo: str) -> str:
    return f"{prefijo}-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _subtotal(costo, cantidad: int) -> Decimal:
    return (Decimal(str(costo)) * cantidad).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _verificar_productos_activos(cur, items: list[dict]) -> None:
    for item in items:
        prod = productos_repository.nombre_y_activo(cur, item["producto_id"])
        if not prod:
            raise ValueError(f"Producto ID {item['producto_id']} no encontrado.")
        if not prod["activo"]:
            raise ValueError(f"El producto '{prod['nombre']}' está dado de baja.")


# ---- ingreso de mercadería (dentro de la transacción del llamador) ------

def _ingresar_mercaderia(cur, usuario_id: int, proveedor: str, notas: str,
                         items: list[dict]) -> dict:
    """items: [{producto_id, cantidad, costo_unitario}]. Devuelve {id, numero, total}."""
    _verificar_productos_activos(cur, items)
    total = sum((_subtotal(i["costo_unitario"], i["cantidad"]) for i in items), Decimal("0"))
    numero = _generar_numero("C")
    compra_id = repo.insertar_compra(cur, numero, usuario_id, proveedor, total, notas)

    for item in items:
        repo.insertar_detalle_compra(cur, compra_id, item,
                                     _subtotal(item["costo_unitario"], item["cantidad"]))
        registrar_entrada(cur, item["producto_id"], item["cantidad"], MOTIVO_COMPRA, usuario_id,
                          referencia_tipo="compra", referencia_id=compra_id,
                          notas=f"Compra {numero}")

    return {"id": compra_id, "numero": numero, "total": float(total)}


def _vincular_compra_proveedor(cur, compra_id: int, proveedor: dict | None,
                               orden_id: int | None, condicion_pago: str,
                               metodo_pago: str | None, fecha_vencimiento=None) -> dict:
    """Registra proveedor, orden y condición de pago de la compra (→ cuentas por pagar)."""
    if condicion_pago == "credito":
        if proveedor is None:
            raise ValueError("Para comprar a crédito debes seleccionar un proveedor.")
        if fecha_vencimiento is None:
            fecha_vencimiento = hoy_local(cur) + timedelta(days=proveedor["dias_credito"])
        metodo_pago = None
    else:
        fecha_vencimiento = None
        metodo_pago = metodo_pago or "efectivo"

    repo.insertar_recepcion(cur, compra_id, orden_id, proveedor["id"] if proveedor else None,
                            condicion_pago, metodo_pago, fecha_vencimiento)
    return {
        "proveedor_id": proveedor["id"] if proveedor else None,
        "condicion_pago": condicion_pago,
        "metodo_pago": metodo_pago,
        "fecha_vencimiento": fecha_vencimiento.isoformat() if fecha_vencimiento else None,
    }


# ---- consultas ----------------------------------------------------------

def listar_compras(limit: int = 50, offset: int = 0, proveedor_id: int | None = None,
                   orden_id: int | None = None) -> list[dict]:
    return repo.listar_compras(cursor(), limit, offset, proveedor_id, orden_id)


def obtener_compra(compra_id: int) -> dict | None:
    cur = cursor()
    compra = repo.obtener_compra(cur, compra_id)
    if compra:
        compra["detalle"] = repo.detalle_compra(cur, compra_id)
    return compra


def listar_ordenes(estado: str | None = None, proveedor_id: int | None = None,
                   limit: int = 100, offset: int = 0) -> list[dict]:
    return repo.listar_ordenes(cursor(), estado, proveedor_id, limit, offset)


def obtener_orden(orden_id: int) -> dict | None:
    """Orden + detalle (pedido/recibido/pendiente) + recepciones."""
    cur = cursor()
    orden = repo.obtener_orden(cur, orden_id)
    if not orden:
        return None
    orden["detalle"] = repo.detalle_orden(cur, orden_id)
    orden["recepciones"] = repo.listar_compras(cur, 100, 0, None, orden_id)
    return orden


# ---- compra directa -----------------------------------------------------

def crear_compra(usuario_id: int, datos: dict) -> dict:
    """Compra sin orden previa, con ENTRADA automática de inventario."""
    with transaccion() as cur:
        proveedor = None
        nombre_proveedor = datos["proveedor"]
        if datos.get("proveedor_id"):
            proveedor = obtener_proveedor_para_compra(cur, datos["proveedor_id"])
            nombre_proveedor = proveedor["razon_social"]

        compra = _ingresar_mercaderia(cur, usuario_id, nombre_proveedor, datos["notas"], datos["items"])
        compra.update(_vincular_compra_proveedor(
            cur, compra["id"], proveedor, None, datos["condicion_pago"],
            datos.get("metodo_pago"), datos.get("fecha_vencimiento"),
        ))
    return compra


# ---- órdenes de compra --------------------------------------------------

def _insertar_detalle_orden(cur, orden_id: int, items: list[dict]) -> Decimal:
    total = Decimal("0")
    for item in items:
        sub = _subtotal(item["costo_unitario"], item["cantidad"])
        repo.insertar_detalle_orden(cur, orden_id, item, sub)
        total += sub
    return total


def _bloquear_orden(cur, orden_id: int) -> dict:
    orden = repo.bloquear_orden(cur, orden_id)
    if not orden:
        raise LookupError("Orden de compra no encontrada.")
    return orden


def crear_orden(usuario_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        obtener_proveedor_para_compra(cur, datos["proveedor_id"])
        _verificar_productos_activos(cur, datos["items"])
        numero = _generar_numero("OC")
        orden_id = repo.insertar_orden(cur, numero, usuario_id, datos)
        total = _insertar_detalle_orden(cur, orden_id, datos["items"])
        repo.fijar_total_orden(cur, orden_id, total)
    return {"id": orden_id, "numero": numero, "total": float(total)}


def actualizar_orden(orden_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        orden = _bloquear_orden(cur, orden_id)
        if orden["estado"] != "pendiente":
            raise ValueError(f"Sólo se puede editar una orden pendiente (estado actual: {orden['estado']}).")
        obtener_proveedor_para_compra(cur, datos["proveedor_id"])
        _verificar_productos_activos(cur, datos["items"])

        repo.borrar_detalle_orden(cur, orden_id)
        total = _insertar_detalle_orden(cur, orden_id, datos["items"])
        repo.actualizar_orden(cur, orden_id, datos, total)
    return {"id": orden_id, "numero": orden["numero"], "total": float(total)}


def cancelar_orden(orden_id: int, usuario_id: int, motivo: str) -> dict:
    with transaccion() as cur:
        orden = _bloquear_orden(cur, orden_id)
        if orden["estado"] not in ESTADOS_ORDEN_ABIERTA:
            raise ValueError(f"La orden ya está '{orden['estado']}'; no se puede cancelar.")
        repo.cancelar_orden(cur, orden_id, usuario_id, motivo)
    return {"id": orden_id, "numero": orden["numero"],
            "recepciones_conservadas": orden["estado"] == "parcial"}


# ---- recepción de mercancía ---------------------------------------------

def recibir_orden(usuario_id: int, orden_id: int, datos: dict) -> dict:
    """Recepción total o parcial de una orden, en una transacción:
    bloquear orden → ingresar mercadería (compra + kardex) → acumular lo
    recibido → vínculo proveedor/condición de pago → estado de la orden."""
    with transaccion() as cur:
        orden = repo.bloquear_orden(cur, orden_id)
        if not orden:
            raise LookupError("Orden de compra no encontrada.")
        if orden["estado"] not in ESTADOS_ORDEN_ABIERTA:
            raise ValueError(f"La orden está '{orden['estado']}'; no admite recepciones.")

        pedido = {d["producto_id"]: d for d in repo.pedido_de_orden(cur, orden_id)}

        items = []
        for item in datos["items"]:
            linea = pedido.get(item["producto_id"])
            if not linea:
                raise ValueError(f"El producto ID {item['producto_id']} no pertenece a la orden {orden['numero']}.")
            pendiente = linea["cantidad"] - linea["cantidad_recibida"]
            if item["cantidad"] > pendiente:
                raise ValueError(f"'{linea['nombre']}': se recibirían {item['cantidad']} pero sólo "
                                 f"quedan {pendiente} por recibir.")
            costo = item["costo_unitario"]
            items.append({
                "producto_id": item["producto_id"],
                "cantidad": item["cantidad"],
                "costo_unitario": float(linea["costo_unitario"]) if costo is None else costo,
            })

        proveedor = obtener_proveedor_para_compra(cur, orden["proveedor_id"], exigir_activo=False)
        notas = datos["notas"] or f"Recepción de la orden {orden['numero']}"
        compra = _ingresar_mercaderia(cur, usuario_id, proveedor["razon_social"], notas, items)

        for item in items:
            repo.sumar_recibido(cur, orden_id, item["producto_id"], item["cantidad"])

        compra.update(_vincular_compra_proveedor(
            cur, compra["id"], proveedor, orden_id, orden["condicion_pago"],
            datos.get("metodo_pago"), datos.get("fecha_vencimiento"),
        ))

        estado = "recibida" if repo.orden_completa(cur, orden_id) else "parcial"
        repo.fijar_estado_orden(cur, orden_id, estado)
    return {"orden_id": orden_id, "orden_numero": orden["numero"], "estado_orden": estado,
            "compra": compra}
