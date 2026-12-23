"""Lógica de negocio de finanzas (RF-09).

Trasladado desde finanzas_movimientos.py, finanzas_ingresos.py,
finanzas_egresos.py, finanzas_balance.py, finanzas_caja_diaria.py,
finanzas_caja_bloqueo.py, finanzas_cuentas_cobrar.py y finanzas_cuentas_pagar.py.

Reglas:
  - Ingresos/egresos = dinero efectivamente cobrado/pagado (flujos de finanzas_repository).
    Las ventas/compras a crédito sólo cuentan lo cobrado/pagado: el resto es
    cuenta por cobrar/pagar. Las ventas anuladas no suman.
  - Caja cerrada: no se registran ni anulan movimientos en EFECTIVO de un día
    cuya caja ya se cerró (el arqueo quedaría descuadrado).
  - Movimientos manuales: sin fecha futura; anulación lógica.
  - Cuentas por pagar: saldo = total − Σ pagos; el pago bloquea la compra
    (FOR UPDATE) para que dos pagos simultáneos no superen el saldo.
  - Cuentas por cobrar: antigüedad por tramos 0-30, 31-60, 61-90, +90 días.
  - Caja diaria: efectivo esperado = apertura + ingresos − egresos en efectivo del día.
"""
from decimal import Decimal

from src.repository import finanzas_repository as repo
from src.repository.base_repository import ErrorDuplicado, cursor, fila_a_dict, transaccion
from src.repository.fechas_repository import hoy_local
from src.schemas.finanzas_schema import ORIGENES_EGRESO, ORIGENES_INGRESO
from src.services.clientes_service import saldo_total_por_cobrar

METODO_CAJA = "efectivo"
TRAMOS = (("0-30", 0, 30), ("31-60", 31, 60), ("61-90", 61, 90), ("+90", 91, None))


def _total_de(grupos: list[dict]) -> float:
    return float(sum((Decimal(str(g["total"])) for g in grupos), Decimal("0")))


def verificar_caja_no_cerrada(cur, fecha) -> None:
    """Dentro de la transacción del llamador (ingresos/egresos manuales, pagos a proveedores)."""
    caja = repo.estado_caja_compartido(cur, fecha)
    if caja and caja["estado"] == "cerrada":
        raise ValueError(f"La caja del {fecha.isoformat()} ya está cerrada: no se pueden "
                         "registrar ni anular movimientos en efectivo de ese día.")


# ---- ingresos y egresos -------------------------------------------------

def _resumen_flujo(flujo: str, desde, hasta, metodo: str | None = None, limit: int = 500) -> dict:
    cur = cursor()
    por_origen = repo.agrupar_flujo(cur, flujo, desde, hasta, "origen", metodo)
    return {
        "desde": desde.isoformat(), "hasta": hasta.isoformat(),
        "total": _total_de(por_origen),
        "por_origen": por_origen,
        "por_metodo": repo.agrupar_flujo(cur, flujo, desde, hasta, "metodo_pago", metodo),
        "movimientos": repo.consultar_flujo(cur, flujo, desde, hasta, metodo, limit),
    }


def listar_ingresos(desde, hasta, metodo: str | None = None) -> dict:
    return _resumen_flujo("ingresos", desde, hasta, metodo)


def listar_egresos(desde, hasta, metodo: str | None = None) -> dict:
    return _resumen_flujo("egresos", desde, hasta, metodo)


def registrar_movimiento(usuario_id: int, tipo: str, datos: dict) -> dict:
    """Ingreso/egreso manual ('ingreso' | 'egreso')."""
    with transaccion() as cur:
        hoy = hoy_local(cur)
        fecha = datos.get("fecha") or hoy
        if fecha > hoy:
            raise ValueError("No se pueden registrar movimientos con fecha futura.")
        if datos["metodo_pago"] == METODO_CAJA:
            verificar_caja_no_cerrada(cur, fecha)
        return repo.insertar_movimiento(cur, tipo, datos, fecha, usuario_id)


def anular_movimiento(usuario_id: int, movimiento_id: int, motivo: str) -> dict:
    with transaccion() as cur:
        mov = repo.bloquear_movimiento(cur, movimiento_id)
        if not mov:
            raise LookupError("Movimiento no encontrado.")
        if mov["anulado"]:
            raise ValueError("El movimiento ya estaba anulado.")
        if mov["metodo_pago"] == METODO_CAJA:
            verificar_caja_no_cerrada(cur, mov["fecha"])
        repo.marcar_movimiento_anulado(cur, movimiento_id, usuario_id, motivo)
    return {"id": movimiento_id, "tipo": mov["tipo"], "monto": float(mov["monto"])}


# ---- balance ------------------------------------------------------------

def _con_etiqueta(grupos: list[dict], etiquetas: dict) -> list[dict]:
    return [{**g, "etiqueta": etiquetas.get(g["clave"], g["clave"])} for g in grupos]


def _devengado(cur, desde, hasta) -> dict:
    ventas, compras = repo.devengado(cur, desde, hasta)
    return {
        "ventas": {"cantidad": ventas["cantidad"], "total": float(ventas["total"])},
        "compras": {"cantidad": compras["cantidad"], "total": float(compras["total"])},
        "resultado": float(Decimal(ventas["total"]) - Decimal(compras["total"])),
    }


def balance_periodo(desde, hasta) -> dict:
    """Flujo de caja (cobrado − pagado), devengado (vendido − comprado) y saldos actuales."""
    cur = cursor()
    ing_origen = repo.agrupar_flujo(cur, "ingresos", desde, hasta, "origen")
    egr_origen = repo.agrupar_flujo(cur, "egresos", desde, hasta, "origen")
    total_ing, total_egr = _total_de(ing_origen), _total_de(egr_origen)
    return {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "ingresos": {
            "total": total_ing,
            "por_origen": _con_etiqueta(ing_origen, ORIGENES_INGRESO),
            "por_metodo": repo.agrupar_flujo(cur, "ingresos", desde, hasta, "metodo_pago"),
        },
        "egresos": {
            "total": total_egr,
            "por_origen": _con_etiqueta(egr_origen, ORIGENES_EGRESO),
            "por_metodo": repo.agrupar_flujo(cur, "egresos", desde, hasta, "metodo_pago"),
        },
        "resultado": float(Decimal(str(total_ing)) - Decimal(str(total_egr))),
        "devengado": _devengado(cur, desde, hasta),
        "cuentas_por_cobrar": saldo_total_por_cobrar(cur),
        "cuentas_por_pagar": repo.total_por_pagar(cur),
    }


def serie_diaria(desde, hasta) -> list[dict]:
    """Ingresos, egresos y neto por día (reporte "Ingresos vs egresos" de RF-10)."""
    return repo.serie_diaria(cursor(), desde, hasta)


# ---- caja diaria --------------------------------------------------------

def _efectivo_del_dia(cur, fecha) -> dict:
    ing = repo.agrupar_flujo(cur, "ingresos", fecha, fecha, "origen", METODO_CAJA)
    egr = repo.agrupar_flujo(cur, "egresos", fecha, fecha, "origen", METODO_CAJA)
    return {"ingresos": _total_de(ing), "egresos": _total_de(egr),
            "ingresos_por_origen": ing, "egresos_por_origen": egr}


def _esperado(apertura, efectivo: dict) -> Decimal:
    return (Decimal(str(apertura)) + Decimal(str(efectivo["ingresos"]))
            - Decimal(str(efectivo["egresos"])))


def resumen_caja(fecha=None) -> dict:
    cur = cursor()
    fecha = fecha or hoy_local(cur)
    caja = repo.caja_con_usuarios(cur, fecha)
    efectivo = _efectivo_del_dia(cur, fecha)
    apertura = caja["monto_apertura"] if caja else 0

    movimientos = (
        [{**m, "tipo": "ingreso"} for m in repo.consultar_flujo(cur, "ingresos", fecha, fecha, METODO_CAJA)]
        + [{**m, "tipo": "egreso"} for m in repo.consultar_flujo(cur, "egresos", fecha, fecha, METODO_CAJA)]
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


def abrir_caja(usuario_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        hoy = hoy_local(cur)
        try:
            caja_id = repo.insertar_caja(cur, hoy, datos["monto_apertura"], usuario_id,
                                         datos.get("notas", ""))
        except ErrorDuplicado:
            raise ValueError(f"La caja del {hoy.isoformat()} ya fue abierta.")
    return {"ok": True, "id": caja_id, "fecha": hoy.isoformat()}


def cerrar_caja(usuario_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        fecha = datos.get("fecha") or hoy_local(cur)
        caja = repo.bloquear_caja(cur, fecha)
        if not caja:
            raise ValueError(f"No hay una caja abierta el {fecha.isoformat()}.")
        if caja["estado"] == "cerrada":
            raise ValueError(f"La caja del {fecha.isoformat()} ya está cerrada.")

        esperado = _esperado(caja["monto_apertura"], _efectivo_del_dia(cur, fecha))
        contado = Decimal(str(datos["monto_contado"]))
        diferencia = contado - esperado
        repo.cerrar_caja(cur, caja["id"], esperado, contado, diferencia, usuario_id,
                         datos.get("notas", ""))
    return {"ok": True, "fecha": fecha.isoformat(), "monto_esperado": float(esperado),
            "monto_contado": float(contado), "diferencia": float(diferencia)}


def listar_cajas(limit: int = 60) -> list[dict]:
    return repo.listar_cajas(cursor(), limit)


# ---- cuentas por cobrar -------------------------------------------------

def _tramo(dias: int) -> str:
    for nombre, minimo, maximo in TRAMOS:
        if dias >= minimo and (maximo is None or dias <= maximo):
            return nombre
    return TRAMOS[0][0]


def listar_cuentas_cobrar(cliente_id: int | None = None) -> dict:
    """Ventas a crédito con saldo de todos los clientes, con antigüedad de la deuda.
    Los cobros se registran con los abonos de clientes (POST /api/clientes/<id>/pagos)."""
    cur = cursor()
    hoy = hoy_local(cur)
    filas = repo.cuentas_cobrar(cur, cliente_id)

    cuentas = []
    por_cliente: dict[int, dict] = {}
    por_tramo = {nombre: Decimal("0") for nombre, _, _ in TRAMOS}
    total = Decimal("0")
    for fila in filas:
        cta = fila_a_dict(fila)
        cuentas.append(cta)
        dias = (hoy - fila["fecha"]).days
        cta["dias"] = dias
        cta["tramo"] = _tramo(dias)
        saldo = Decimal(str(cta["saldo"]))
        total += saldo
        por_tramo[cta["tramo"]] += saldo
        grupo = por_cliente.setdefault(cta["cliente_id"], {
            "cliente_id": cta["cliente_id"], "cliente": cta["cliente"],
            "telefono": cta["telefono"], "ventas": 0, "saldo": Decimal("0"), "dias_max": 0})
        grupo["ventas"] += 1
        grupo["saldo"] += saldo
        grupo["dias_max"] = max(grupo["dias_max"], dias)

    return {
        "total": float(total),
        "cuentas": cuentas,
        "por_cliente": sorted(({**g, "saldo": float(g["saldo"])} for g in por_cliente.values()),
                              key=lambda g: -g["saldo"]),
        "por_antiguedad": [{"tramo": t, "saldo": float(s)} for t, s in por_tramo.items()],
    }


# ---- cuentas por pagar --------------------------------------------------

def saldo_proveedor(cur, proveedor_id: int) -> Decimal:
    return Decimal(str(repo.saldo_proveedor(cur, proveedor_id)))


def total_por_pagar(cur) -> float:
    """KPI 'Por pagar' del panel."""
    return repo.total_por_pagar(cur)


def listar_cuentas_pagar(proveedor_id: int | None = None) -> dict:
    cur = cursor()
    hoy = hoy_local(cur)
    filas = repo.cuentas_pagar(cur, proveedor_id)

    cuentas, total, vencido = [], Decimal("0"), Decimal("0")
    por_proveedor: dict = {}
    for fila in filas:
        cta = fila_a_dict(fila)
        venc = fila["fecha_vencimiento"]
        cta["dias_para_vencer"] = (venc - hoy).days if venc else None
        cta["vencida"] = bool(venc and venc < hoy)
        saldo = Decimal(str(fila["saldo"]))
        total += saldo
        if cta["vencida"]:
            vencido += saldo
        clave = cta["proveedor_id"] or 0
        grupo = por_proveedor.setdefault(clave, {
            "proveedor_id": cta["proveedor_id"], "proveedor": cta["proveedor"],
            "compras": 0, "saldo": Decimal("0"), "vencido": Decimal("0")})
        grupo["compras"] += 1
        grupo["saldo"] += saldo
        if cta["vencida"]:
            grupo["vencido"] += saldo
        cuentas.append(cta)

    return {
        "total": float(total),
        "vencido": float(vencido),
        "por_vencer": float(total - vencido),
        "cuentas": cuentas,
        "por_proveedor": sorted(
            ({**g, "saldo": float(g["saldo"]), "vencido": float(g["vencido"])} for g in por_proveedor.values()),
            key=lambda g: -g["saldo"]),
    }


def registrar_pago_proveedor(usuario_id: int, datos: dict) -> dict:
    """Paga (total o parcialmente) una compra a crédito."""
    with transaccion() as cur:
        compra = repo.bloquear_compra_para_pago(cur, datos["compra_id"])
        if not compra:
            raise LookupError("Compra no encontrada.")
        if compra["condicion_pago"] != "credito":
            raise ValueError(f"La compra {compra['numero']} fue al contado: no tiene saldo por pagar.")

        saldo = Decimal(str(compra["total"])) - Decimal(str(repo.pagado_compra(cur, compra["id"])))
        monto = Decimal(str(datos["monto"]))
        if saldo <= 0:
            raise ValueError(f"La compra {compra['numero']} ya está pagada.")
        if monto > saldo:
            raise ValueError(f"El monto supera el saldo de la compra (S/ {saldo:.2f}).")

        if datos["metodo_pago"] == METODO_CAJA:
            verificar_caja_no_cerrada(cur, hoy_local(cur))

        pago_id = repo.insertar_pago_proveedor(cur, compra["id"], compra["proveedor_id"], monto,
                                               datos["metodo_pago"], usuario_id,
                                               datos.get("notas", ""))
    return {"ok": True, "pago_id": pago_id, "compra_id": compra["id"], "numero": compra["numero"],
            "monto": float(monto), "saldo_restante": float(saldo - monto)}


def listar_pagos_proveedores(proveedor_id: int | None = None, compra_id: int | None = None,
                             limit: int = 100) -> list[dict]:
    return repo.listar_pagos_proveedores(cursor(), proveedor_id, compra_id, limit)
