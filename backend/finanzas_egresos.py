"""Egresos (RF-09).

Responsabilidad: definir de dónde salen los egresos y registrar los manuales.
Fuentes (dinero efectivamente pagado):
  - 'compra'          → compras/recepciones al CONTADO por su total (las compras
                        antiguas sin condición registrada se consideran al contado
                        y en efectivo, como funcionaban antes)
  - 'pago_proveedor'  → pagos/abonos a compras a crédito (pagos_proveedores)
  - 'manual'          → movimientos_financieros tipo 'egreso' no anulados
Las compras a crédito sólo cuentan lo pagado: el resto es cuenta por pagar
(finanzas_cuentas_pagar).
"""
from fechas_periodo import SQL_FECHA_LOCAL
from finanzas_movimientos import registrar_movimiento, resumen_flujo

ORIGENES_EGRESO = {"compra": "Compras al contado", "pago_proveedor": "Pagos a proveedores",
                   "manual": "Otros egresos"}

SQL_FUENTES_EGRESOS = f"""
    SELECT {SQL_FECHA_LOCAL('c.fecha')} AS fecha, c.fecha AS momento, 'compra' AS origen,
           c.id AS referencia_id, c.numero AS referencia,
           'Compra al contado' || CASE WHEN c.proveedor <> '' THEN ' - ' || c.proveedor ELSE '' END AS concepto,
           COALESCE(rc.metodo_pago, 'efectivo') AS metodo_pago, c.total AS monto
    FROM compras c
    LEFT JOIN recepciones_compra rc ON rc.compra_id = c.id
    WHERE COALESCE(rc.condicion_pago, 'contado') = 'contado'
    UNION ALL
    SELECT {SQL_FECHA_LOCAL('pp.fecha')}, pp.fecha, 'pago_proveedor', pp.id, c.numero,
           'Pago a ' || COALESCE(pr.razon_social, NULLIF(c.proveedor, ''), 'proveedor'),
           pp.metodo_pago, pp.monto
    FROM pagos_proveedores pp
    JOIN compras c ON c.id = pp.compra_id
    LEFT JOIN proveedores pr ON pr.id = pp.proveedor_id
    UNION ALL
    SELECT mf.fecha, mf.creado_en, 'manual', mf.id, mf.categoria, mf.concepto,
           mf.metodo_pago, mf.monto
    FROM movimientos_financieros mf
    WHERE mf.tipo = 'egreso' AND NOT mf.anulado
"""


def listar_egresos(cur, desde, hasta, metodo: str | None = None) -> dict:
    return resumen_flujo(cur, SQL_FUENTES_EGRESOS, desde, hasta, metodo)


def registrar_egreso(db, usuario_id: int, datos: dict) -> dict:
    return registrar_movimiento(db, usuario_id, "egreso", datos)
