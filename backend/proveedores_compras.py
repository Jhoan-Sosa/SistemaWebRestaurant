"""Integración Compras ↔ Proveedores ↔ Cuentas por pagar.

Responsabilidad: dentro de la transacción de la compra/recepción, registrar en
recepciones_compra de qué proveedor (y orden) proviene una compra y su
condición de pago:
  - contado → egreso inmediato (con su método de pago; cuenta para la caja si es efectivo)
  - credito → genera una cuenta por pagar con fecha de vencimiento
              (por defecto: fecha de hoy + días de crédito del proveedor)
"""
from datetime import timedelta

from fechas_periodo import hoy_local


def obtener_proveedor_para_compra(cur, proveedor_id: int, exigir_activo: bool = True) -> dict:
    cur.execute("SELECT id, razon_social, activo, dias_credito FROM proveedores WHERE id = %s",
                (proveedor_id,))
    prov = cur.fetchone()
    if not prov:
        raise ValueError("El proveedor seleccionado no existe.")
    if exigir_activo and not prov["activo"]:
        raise ValueError(f"El proveedor '{prov['razon_social']}' está dado de baja.")
    return prov


def vincular_compra_proveedor(cur, compra_id: int, proveedor: dict | None,
                              orden_id: int | None, condicion_pago: str,
                              metodo_pago: str | None, fecha_vencimiento=None) -> dict:
    """Inserta el vínculo (sin commit). Devuelve la condición aplicada."""
    if condicion_pago == "credito":
        if proveedor is None:
            raise ValueError("Para comprar a crédito debes seleccionar un proveedor.")
        if fecha_vencimiento is None:
            fecha_vencimiento = hoy_local(cur) + timedelta(days=proveedor["dias_credito"])
        metodo_pago = None
    else:
        fecha_vencimiento = None
        metodo_pago = metodo_pago or "efectivo"

    cur.execute(
        """INSERT INTO recepciones_compra
               (compra_id, orden_id, proveedor_id, condicion_pago, metodo_pago, fecha_vencimiento)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (compra_id, orden_id, proveedor["id"] if proveedor else None,
         condicion_pago, metodo_pago, fecha_vencimiento),
    )
    return {
        "proveedor_id": proveedor["id"] if proveedor else None,
        "condicion_pago": condicion_pago,
        "metodo_pago": metodo_pago,
        "fecha_vencimiento": fecha_vencimiento.isoformat() if fecha_vencimiento else None,
    }
