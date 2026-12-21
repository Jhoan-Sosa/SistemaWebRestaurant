"""Motor común de ingresos y egresos (RF-09).

Responsabilidad: lo que comparten finanzas_ingresos y finanzas_egresos, para
no duplicarlo:
  - consultar_flujo  → filas de un flujo (ingresos o egresos) en un período,
                       opcionalmente filtradas por método de pago.
  - agrupar_flujo    → totales del flujo agrupados por origen, método o día.
  - registrar_movimiento / anular_movimiento → ingresos/egresos manuales,
    en una transacción que verifica que la caja del día no esté cerrada si el
    movimiento es en efectivo.

Un "flujo" es una consulta SQL (UNION ALL de varias fuentes) que devuelve las
columnas: fecha, momento, origen, referencia_id, referencia, concepto,
metodo_pago, monto. Usa los parámetros con nombre %(tz)s, %(desde)s, %(hasta)s.
"""
from decimal import Decimal

from fechas_periodo import hoy_local, parametros_periodo
from finanzas_caja_bloqueo import verificar_caja_no_cerrada
from serializacion_json import fila_a_dict, filas_a_lista

_AGRUPABLES = ("origen", "metodo_pago", "fecha")


def consultar_flujo(cur, sql_fuentes: str, desde, hasta, metodo: str | None = None,
                    limit: int | None = None) -> list[dict]:
    params = parametros_periodo(desde, hasta)
    sql = f"SELECT * FROM ({sql_fuentes}) f WHERE f.fecha BETWEEN %(desde)s AND %(hasta)s"
    if metodo:
        sql += " AND f.metodo_pago = %(metodo)s"
        params["metodo"] = metodo
    sql += " ORDER BY f.momento DESC, f.referencia_id DESC"
    if limit:
        sql += " LIMIT %(limit)s"
        params["limit"] = limit
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def agrupar_flujo(cur, sql_fuentes: str, desde, hasta, campo: str,
                  metodo: str | None = None) -> list[dict]:
    if campo not in _AGRUPABLES:
        raise ValueError(f"No se puede agrupar por '{campo}'.")
    params = parametros_periodo(desde, hasta)
    filtro = ""
    if metodo:
        filtro = " AND f.metodo_pago = %(metodo)s"
        params["metodo"] = metodo
    cur.execute(
        f"""SELECT f.{campo} AS clave, COUNT(*) AS cantidad, COALESCE(SUM(f.monto), 0) AS total
            FROM ({sql_fuentes}) f
            WHERE f.fecha BETWEEN %(desde)s AND %(hasta)s{filtro}
            GROUP BY f.{campo} ORDER BY {'f.fecha' if campo == 'fecha' else 'total DESC'}""",
        params,
    )
    return filas_a_lista(cur.fetchall())


def total_de(grupos: list[dict]) -> float:
    return float(sum((Decimal(str(g["total"])) for g in grupos), Decimal("0")))


def resumen_flujo(cur, sql_fuentes: str, desde, hasta, metodo: str | None = None,
                  limit: int = 500) -> dict:
    por_origen = agrupar_flujo(cur, sql_fuentes, desde, hasta, "origen", metodo)
    return {
        "desde": desde.isoformat(), "hasta": hasta.isoformat(),
        "total": total_de(por_origen),
        "por_origen": por_origen,
        "por_metodo": agrupar_flujo(cur, sql_fuentes, desde, hasta, "metodo_pago", metodo),
        "movimientos": consultar_flujo(cur, sql_fuentes, desde, hasta, metodo, limit),
    }


def registrar_movimiento(db, usuario_id: int, tipo: str, datos: dict) -> dict:
    """Inserta un ingreso/egreso manual. Hace commit."""
    cur = db.cursor()
    hoy = hoy_local(cur)
    fecha = datos.get("fecha") or hoy
    if fecha > hoy:
        raise ValueError("No se pueden registrar movimientos con fecha futura.")
    if datos["metodo_pago"] == "efectivo":
        verificar_caja_no_cerrada(cur, fecha)
    cur.execute(
        """INSERT INTO movimientos_financieros
               (tipo, categoria, concepto, monto, metodo_pago, fecha, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
        (tipo, datos["categoria"], datos["concepto"], datos["monto"], datos["metodo_pago"],
         fecha, usuario_id, datos.get("notas", "")),
    )
    movimiento = fila_a_dict(cur.fetchone())
    db.commit()
    return movimiento


def anular_movimiento(db, usuario_id: int, movimiento_id: int, motivo: str) -> dict:
    """Anulación lógica de un ingreso/egreso manual. Hace commit."""
    cur = db.cursor()
    cur.execute("SELECT * FROM movimientos_financieros WHERE id = %s FOR UPDATE", (movimiento_id,))
    mov = cur.fetchone()
    if not mov:
        raise LookupError("Movimiento no encontrado.")
    if mov["anulado"]:
        raise ValueError("El movimiento ya estaba anulado.")
    if mov["metodo_pago"] == "efectivo":
        verificar_caja_no_cerrada(cur, mov["fecha"])
    cur.execute(
        """UPDATE movimientos_financieros
           SET anulado = TRUE, anulado_en = NOW(), anulado_por = %s, motivo_anulacion = %s
           WHERE id = %s""",
        (usuario_id, motivo, movimiento_id),
    )
    db.commit()
    return {"id": movimiento_id, "tipo": mov["tipo"], "monto": float(mov["monto"])}
