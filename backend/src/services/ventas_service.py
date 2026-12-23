"""Lógica de negocio de ventas (RF-05).

Responsabilidad: reglas de venta, cálculos y transacciones. Usa
ventas_repository para el SQL y base_repository.transaccion() para que cada
operación de escritura sea atómica (COMMIT al terminar, ROLLBACK ante error).

Contenido trasladado desde:
  ventas_calculos.py   → calcular_subtotal_item, calcular_totales
  ventas_inventario.py → verificar_stock, _descontar_stock, _revertir_stock
  ventas_registro.py   → crear_venta, _generar_numero
  ventas_anulacion.py  → anular_venta
  ventas_consulta.py   → listar_ventas, obtener_venta

Integraciones con otros servicios (dentro de la misma transacción):
  inventario_service → único punto que modifica productos.stock + kardex.
  clientes_service   → vínculo venta ↔ cliente y pago inicial (RF-07).

Notas fiscales (Perú): los precios ya incluyen IGV; 'impuesto' queda en 0.00.
Para desglosarlo en el futuro: impuesto = total * 18 / 118.
"""
import secrets
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal

from src.repository import productos_repository
from src.repository import ventas_repository as repo
from src.repository.base_repository import cursor, transaccion
from src.schemas.inventario_schema import MOTIVO_ANULACION_VENTA, MOTIVO_VENTA
from src.services.clientes_service import info_anulacion_cliente, vincular_venta_cliente
from src.services.inventario_service import registrar_entrada, registrar_salida


# ---- cálculos (Decimal para evitar errores de punto flotante) ----------

def calcular_subtotal_item(precio_unitario: float, cantidad: int,
                           descuento_item: float = 0.0) -> float:
    """Subtotal de un ítem = precio × cantidad − descuento_item. Mínimo 0."""
    precio = Decimal(str(precio_unitario))
    cant   = Decimal(str(cantidad))
    desc   = Decimal(str(descuento_item))
    result = max((precio * cant) - desc, Decimal("0"))
    return float(result.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def calcular_totales(items: list[dict], descuento_global: float = 0.0) -> dict[str, float]:
    """Recibe items (precio_unitario, cantidad, descuento_item) y devuelve subtotal,
    descuento, impuesto y total."""
    subtotal = Decimal("0.00")
    for item in items:
        subtotal += Decimal(str(calcular_subtotal_item(
            item["precio_unitario"], item["cantidad"], item.get("descuento_item", 0.0),
        )))

    desc = Decimal(str(descuento_global)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    base = max(subtotal - desc, Decimal("0"))

    return {
        "subtotal":  float(subtotal),
        "descuento": float(desc),
        "impuesto":  0.0,   # IGV incluido en precio; desglosar cuando se requiera
        "total":     float(base),
    }


# ---- stock -------------------------------------------------------------

def verificar_stock(cur, items: list[dict]) -> str | None:
    """Comprueba stock suficiente sumando ítems repetidos. Devuelve el primer error o None."""
    requerido: dict[int, int] = {}
    for item in items:
        requerido[item["producto_id"]] = requerido.get(item["producto_id"], 0) + item["cantidad"]

    for producto_id, cantidad in requerido.items():
        producto = productos_repository.stock_activo(cur, producto_id)
        if not producto:
            return f"Producto ID {producto_id} no encontrado o inactivo."
        if producto["stock"] < cantidad:
            return (
                f"Stock insuficiente para '{producto['nombre']}': "
                f"disponible {producto['stock']}, solicitado {cantidad}."
            )
    return None


def _descontar_stock(cur, items: list[dict], venta_id: int, usuario_id: int, numero: str) -> None:
    """SALIDA de inventario por cada ítem de la venta (kardex con referencia a la venta)."""
    for item in items:
        registrar_salida(cur, item["producto_id"], item["cantidad"], MOTIVO_VENTA, usuario_id,
                         referencia_tipo="venta", referencia_id=venta_id,
                         notas=f"Venta {numero}".strip())


def _revertir_stock(cur, venta_id: int, usuario_id: int, numero: str) -> None:
    """ENTRADA de inventario por cada ítem al anular la venta."""
    for detalle in repo.detalle_para_reversion(cur, venta_id):
        registrar_entrada(cur, detalle["producto_id"], detalle["cantidad"],
                          MOTIVO_ANULACION_VENTA, usuario_id,
                          referencia_tipo="venta", referencia_id=venta_id,
                          notas=f"Anulación de venta {numero}".strip())


# ---- consultas ---------------------------------------------------------

def listar_ventas(estado: str | None = None, limit: int = 50, offset: int = 0) -> list[dict]:
    return repo.listar(cursor(), estado, limit, offset)


def obtener_venta(venta_id: int) -> dict | None:
    """Venta con su detalle completo, o None si no existe."""
    cur = cursor()
    venta = repo.obtener_cabecera(cur, venta_id)
    if venta is None:
        return None
    venta["detalle"] = repo.obtener_detalle(cur, venta_id)
    return venta


# ---- registro ----------------------------------------------------------

def _generar_numero() -> str:
    """Número de venta único: V-YYYYMMDD-XXXXXX (hex)."""
    return f"V-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def crear_venta(usuario_id: int, data: dict) -> dict:
    """
    Crea la venta, su detalle, la salida de stock y el vínculo con el cliente
    en una sola transacción. Lanza ValueError si hay problemas de stock o datos.

    Flujo: verificar stock → totales y número → cabecera → detalle →
    salida de stock (kardex) → vínculo con cliente (RF-07) → COMMIT.
    """
    items = [
        {
            "producto_id":     int(item["producto_id"]),
            "cantidad":        int(item["cantidad"]),
            "precio_unitario": float(item["precio_unitario"]),
            "descuento_item":  float(item.get("descuento_item", 0)),
        }
        for item in data["items"]
    ]
    metodo_pago      = data["metodo_pago"]
    descuento_global = float(data.get("descuento", 0))
    notas            = data.get("notas", "").strip()

    with transaccion() as cur:
        error_stock = verificar_stock(cur, items)
        if error_stock:
            raise ValueError(error_stock)

        totales  = calcular_totales(items, descuento_global)
        numero   = _generar_numero()
        venta_id = repo.insertar_venta(cur, numero, usuario_id, totales, metodo_pago, notas)

        for item in items:
            sub_item = calcular_subtotal_item(
                item["precio_unitario"], item["cantidad"], item["descuento_item"],
            )
            repo.insertar_detalle(cur, venta_id, item, sub_item)

        _descontar_stock(cur, items, venta_id, usuario_id, numero)
        cliente = vincular_venta_cliente(cur, venta_id, totales["total"], data, usuario_id)

    return {"id": venta_id, "numero": numero, **totales, "cliente": cliente}


# ---- anulación ---------------------------------------------------------

def anular_venta(venta_id: int, usuario_id: int) -> dict:
    """
    Marca la venta como 'anulada' y devuelve el stock, en una sola transacción.
    Solo se anulan ventas 'activa'; la fila se bloquea (FOR UPDATE) contra
    dobles anulaciones. Si tenía cliente, se informa el monto ya pagado.
    Lanza ValueError si la venta no existe o ya está anulada.
    """
    with transaccion() as cur:
        venta = repo.bloquear_venta(cur, venta_id)
        if not venta:
            raise ValueError("Venta no encontrada.")
        if venta["estado"] == "anulada":
            raise ValueError(f"La venta {venta['numero']} ya está anulada.")

        _revertir_stock(cur, venta_id, usuario_id, venta["numero"])
        cliente = info_anulacion_cliente(cur, venta_id)
        repo.marcar_anulada(cur, venta_id, usuario_id)

    return {"ok": True, "id": venta_id, "numero": venta["numero"], "estado": "anulada",
            "cliente": cliente}
