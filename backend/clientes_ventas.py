"""Integración RF-05 ↔ RF-07: vínculo de una venta con un cliente.

Responsabilidad:
  - validar_datos_cliente_venta → valida cliente_id, condicion_pago y monto_inicial
    que el punto de venta envía opcionalmente junto con la venta.
  - vincular_venta_cliente      → dentro de la transacción de la venta, registra
    el vínculo en ventas_clientes y, si es a crédito con pago inicial, el pago.
  - info_anulacion_cliente      → al anular, informa cuánto había pagado el cliente
    (el saldo se recalcula solo porque la venta anulada deja de sumar).

Reglas:
  - Sin cliente_id la venta es anónima y al contado (comportamiento original).
  - 'credito' exige cliente_id. monto_inicial (opcional) debe ser < total.
"""
from decimal import Decimal

from clientes_saldo import insertar_pago
from validaciones_comunes import es_entero, es_numero

CONDICIONES_PAGO = ("contado", "credito")


def validar_datos_cliente_venta(data: dict) -> str | None:
    cliente_id = data.get("cliente_id")
    condicion = data.get("condicion_pago", "contado") or "contado"
    if cliente_id is not None and (not es_entero(cliente_id) or cliente_id <= 0):
        return "'cliente_id' no es válido."
    if condicion not in CONDICIONES_PAGO:
        return "La condición de pago debe ser 'contado' o 'credito'."
    if condicion == "credito" and cliente_id is None:
        return "Para vender a crédito debes seleccionar un cliente."
    monto_inicial = data.get("monto_inicial", 0) or 0
    if not es_numero(monto_inicial) or monto_inicial < 0:
        return "El pago inicial debe ser un número >= 0."
    if condicion == "contado" and monto_inicial:
        return "El pago inicial sólo aplica a ventas a crédito."
    return None


def vincular_venta_cliente(cur, venta_id: int, total: float, data: dict,
                           usuario_id: int) -> dict | None:
    """Registra el vínculo (sin commit). Lanza ValueError si el cliente no es válido."""
    cliente_id = data.get("cliente_id")
    if cliente_id is None:
        return None
    cliente_id = int(cliente_id)
    condicion = data.get("condicion_pago", "contado") or "contado"

    cur.execute("SELECT nombre, activo FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
    cliente = cur.fetchone()
    if not cliente:
        raise ValueError("El cliente seleccionado no existe.")
    if not cliente["activo"]:
        raise ValueError(f"El cliente '{cliente['nombre']}' está dado de baja.")

    cur.execute(
        "INSERT INTO ventas_clientes (venta_id, cliente_id, condicion_pago) VALUES (%s, %s, %s)",
        (venta_id, cliente_id, condicion),
    )

    total_dec = Decimal(str(total))
    pagado = total_dec
    if condicion == "credito":
        inicial = Decimal(str(data.get("monto_inicial", 0) or 0)).quantize(Decimal("0.01"))
        if inicial >= total_dec and total_dec > 0:
            raise ValueError("El pago inicial cubre el total: registra la venta al contado.")
        if inicial > 0:
            insertar_pago(cur, cliente_id, venta_id, inicial, data["metodo_pago"],
                          "inicial", usuario_id, "Pago inicial de la venta")
        pagado = inicial

    return {
        "cliente_id": cliente_id,
        "cliente_nombre": cliente["nombre"],
        "condicion_pago": condicion,
        "pagado": float(pagado),
        "saldo": float(total_dec - pagado),
    }


def info_anulacion_cliente(cur, venta_id: int) -> dict | None:
    """Datos del cliente de una venta que se está anulando (o None si era anónima)."""
    cur.execute(
        """SELECT vc.cliente_id, vc.condicion_pago, c.nombre AS cliente_nombre,
                  (SELECT COALESCE(SUM(monto), 0) FROM pagos_clientes WHERE venta_id = %s) AS pagado
           FROM ventas_clientes vc JOIN clientes c ON c.id = vc.cliente_id
           WHERE vc.venta_id = %s""",
        (venta_id, venta_id),
    )
    fila = cur.fetchone()
    if not fila:
        return None
    return {
        "cliente_id": fila["cliente_id"],
        "cliente_nombre": fila["cliente_nombre"],
        "condicion_pago": fila["condicion_pago"],
        # Pagos ya recibidos de una venta a crédito anulada → devolver al cliente
        "pagos_a_devolver": float(fila["pagado"]) if fila["condicion_pago"] == "credito" else None,
    }
