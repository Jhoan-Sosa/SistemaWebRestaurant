"""Caja diaria (RF-09): apertura, arqueo y cierre de efectivo por día.

Responsabilidad:
  - resumen_caja → monto de apertura + ingresos en EFECTIVO − egresos en EFECTIVO
                   del día = efectivo esperado; con el detalle de movimientos.
  - abrir_caja   → registra la apertura del día de hoy (una caja por día).
  - cerrar_caja  → guarda el efectivo esperado, el contado y la diferencia.
                   Bloquea la caja (FOR UPDATE) mientras calcula el arqueo.
  - listar_cajas → historial de cajas.

Los ingresos/egresos se leen de los mismos flujos que usa el balance
(finanzas_ingresos / finanzas_egresos), filtrados por método 'efectivo'.
"""
from decimal import Decimal

import psycopg2

from fechas_periodo import hoy_local
from finanzas_egresos import SQL_FUENTES_EGRESOS
from finanzas_ingresos import SQL_FUENTES_INGRESOS
from finanzas_movimientos import agrupar_flujo, consultar_flujo, total_de
from serializacion_json import fila_a_dict, filas_a_lista

METODO_CAJA = "efectivo"


def _efectivo_del_dia(cur, fecha) -> dict:
    ing = agrupar_flujo(cur, SQL_FUENTES_INGRESOS, fecha, fecha, "origen", METODO_CAJA)
    egr = agrupar_flujo(cur, SQL_FUENTES_EGRESOS, fecha, fecha, "origen", METODO_CAJA)
    return {"ingresos": total_de(ing), "egresos": total_de(egr),
            "ingresos_por_origen": ing, "egresos_por_origen": egr}


def _esperado(apertura, efectivo: dict) -> Decimal:
    return (Decimal(str(apertura)) + Decimal(str(efectivo["ingresos"]))
            - Decimal(str(efectivo["egresos"])))


def resumen_caja(cur, fecha=None) -> dict:
    fecha = fecha or hoy_local(cur)
    cur.execute(
        """SELECT cd.*, ua.nombre AS abierta_por_nombre, uc.nombre AS cerrada_por_nombre
           FROM cajas_diarias cd
           LEFT JOIN usuarios ua ON ua.id = cd.abierta_por
           LEFT JOIN usuarios uc ON uc.id = cd.cerrada_por
           WHERE cd.fecha = %s""",
        (fecha,),
    )
    caja = cur.fetchone()
    efectivo = _efectivo_del_dia(cur, fecha)
    apertura = caja["monto_apertura"] if caja else 0

    movimientos = (
        [{**m, "tipo": "ingreso"} for m in consultar_flujo(cur, SQL_FUENTES_INGRESOS, fecha, fecha, METODO_CAJA)]
        + [{**m, "tipo": "egreso"} for m in consultar_flujo(cur, SQL_FUENTES_EGRESOS, fecha, fecha, METODO_CAJA)]
    )
    movimientos.sort(key=lambda m: m["momento"] or "", reverse=True)

    return {
        "fecha": fecha.isoformat(),
        "estado": caja["estado"] if caja else "sin_abrir",
        "es_hoy": fecha == hoy_local(cur),
        "caja": fila_a_dict(caja) if caja else None,
        "monto_apertura": float(apertura),
        "ingresos_efectivo": efectivo["ingresos"],
        "egresos_efectivo": efectivo["egresos"],
        "ingresos_por_origen": efectivo["ingresos_por_origen"],
        "egresos_por_origen": efectivo["egresos_por_origen"],
        "efectivo_esperado": float(_esperado(apertura, efectivo)),
        "movimientos": movimientos,
    }


def abrir_caja(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()
    hoy = hoy_local(cur)
    try:
        cur.execute(
            """INSERT INTO cajas_diarias (fecha, monto_apertura, abierta_por, notas_apertura)
               VALUES (%s, %s, %s, %s) RETURNING id""",
            (hoy, datos["monto_apertura"], usuario_id, datos.get("notas", "")),
        )
    except psycopg2.errors.UniqueViolation:
        db.rollback()
        raise ValueError(f"La caja del {hoy.isoformat()} ya fue abierta.")
    caja_id = cur.fetchone()["id"]
    db.commit()
    return {"ok": True, "id": caja_id, "fecha": hoy.isoformat()}


def cerrar_caja(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()
    fecha = datos.get("fecha") or hoy_local(cur)
    cur.execute("SELECT * FROM cajas_diarias WHERE fecha = %s FOR UPDATE", (fecha,))
    caja = cur.fetchone()
    if not caja:
        raise ValueError(f"No hay una caja abierta el {fecha.isoformat()}.")
    if caja["estado"] == "cerrada":
        raise ValueError(f"La caja del {fecha.isoformat()} ya está cerrada.")

    esperado = _esperado(caja["monto_apertura"], _efectivo_del_dia(cur, fecha))
    contado = Decimal(str(datos["monto_contado"]))
    diferencia = contado - esperado
    cur.execute(
        """UPDATE cajas_diarias
           SET estado = 'cerrada', monto_esperado = %s, monto_contado = %s, diferencia = %s,
               cerrada_por = %s, cerrada_en = NOW(), notas_cierre = %s
           WHERE id = %s""",
        (esperado, contado, diferencia, usuario_id, datos.get("notas", ""), caja["id"]),
    )
    db.commit()
    return {"ok": True, "fecha": fecha.isoformat(), "monto_esperado": float(esperado),
            "monto_contado": float(contado), "diferencia": float(diferencia)}


def listar_cajas(cur, limit: int = 60) -> list[dict]:
    cur.execute(
        """SELECT cd.id, cd.fecha, cd.estado, cd.monto_apertura, cd.monto_esperado,
                  cd.monto_contado, cd.diferencia, cd.abierta_en, cd.cerrada_en,
                  ua.nombre AS abierta_por, uc.nombre AS cerrada_por
           FROM cajas_diarias cd
           LEFT JOIN usuarios ua ON ua.id = cd.abierta_por
           LEFT JOIN usuarios uc ON uc.id = cd.cerrada_por
           ORDER BY cd.fecha DESC LIMIT %s""",
        (limit,),
    )
    return filas_a_lista(cur.fetchall())
