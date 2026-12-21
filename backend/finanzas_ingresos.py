"""Ingresos (RF-09).

Responsabilidad: definir de dónde salen los ingresos y registrar los manuales.
Fuentes (dinero efectivamente cobrado):
  - 'venta'          → ventas ACTIVAS al contado (anónimas o con cliente), por su total
  - 'cobro_cliente'  → pagos iniciales y abonos de clientes a ventas a crédito ACTIVAS
  - 'manual'         → movimientos_financieros tipo 'ingreso' no anulados
Las ventas anuladas no suman (su dinero se devuelve). Las ventas a crédito
sólo cuentan lo cobrado: el resto es cuenta por cobrar (finanzas_cuentas_cobrar).
"""
from fechas_periodo import SQL_FECHA_LOCAL
from finanzas_movimientos import registrar_movimiento, resumen_flujo

ORIGENES_INGRESO = {"venta": "Ventas al contado", "cobro_cliente": "Cobros a clientes",
                    "manual": "Otros ingresos"}

SQL_FUENTES_INGRESOS = f"""
    SELECT {SQL_FECHA_LOCAL('v.fecha')} AS fecha, v.fecha AS momento, 'venta' AS origen,
           v.id AS referencia_id, v.numero AS referencia,
           'Venta al contado' || COALESCE(' - ' || c.nombre, '') AS concepto,
           v.metodo_pago, v.total AS monto
    FROM ventas v
    LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
    LEFT JOIN clientes c ON c.id = vc.cliente_id
    WHERE v.estado = 'activa' AND COALESCE(vc.condicion_pago, 'contado') = 'contado'
    UNION ALL
    SELECT {SQL_FECHA_LOCAL('pc.fecha')}, pc.fecha, 'cobro_cliente', pc.id, v.numero,
           (CASE pc.tipo WHEN 'inicial' THEN 'Pago inicial de ' ELSE 'Abono de ' END) || c.nombre,
           pc.metodo_pago, pc.monto
    FROM pagos_clientes pc
    JOIN ventas v ON v.id = pc.venta_id
    JOIN clientes c ON c.id = pc.cliente_id
    WHERE v.estado = 'activa'
    UNION ALL
    SELECT mf.fecha, mf.creado_en, 'manual', mf.id, mf.categoria, mf.concepto,
           mf.metodo_pago, mf.monto
    FROM movimientos_financieros mf
    WHERE mf.tipo = 'ingreso' AND NOT mf.anulado
"""


def listar_ingresos(cur, desde, hasta, metodo: str | None = None) -> dict:
    return resumen_flujo(cur, SQL_FUENTES_INGRESOS, desde, hasta, metodo)


def registrar_ingreso(db, usuario_id: int, datos: dict) -> dict:
    return registrar_movimiento(db, usuario_id, "ingreso", datos)
