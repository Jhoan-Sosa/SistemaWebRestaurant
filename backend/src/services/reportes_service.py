"""Generación de reportes (RF-10) con el formato común de reporte_schema.

Trasladado desde reportes_ventas_periodo.py, reportes_productos_mas_vendidos.py,
reportes_ingresos_vs_egresos.py y reportes_estado_inventario.py (su lógica de
armado; el SQL está en reportes_repository).

  ventas                  → totales por día/semana/mes, por método y condición
                            de pago; sólo suman las activas, las anuladas aparte.
  productos_mas_vendidos  → ranking por unidades (ventas activas) y por categoría;
                            el importe es el subtotal del ítem (antes del descuento global).
  ingresos_egresos        → balance de RF-09 (finanzas_service) como reporte: serie
                            diaria con acumulado y desglose por origen. No recalcula.
  inventario              → foto actual: stock, umbral, alerta, valorización a precio
                            de venta y a último costo, resumen por categoría (mismo
                            criterio de stock bajo que inventario: productos_service).
  exportador(formato)     → módulo de exportación PDF/Excel (importación diferida:
                            si falta la librería, sólo falla la exportación).
"""
from decimal import Decimal

from src.repository import reportes_repository as repo
from src.repository.base_repository import cursor
from src.schemas.reporte_schema import columna, dato, porcentaje, reporte, subtitulo_periodo, tabla
from src.schemas.venta_schema import etiqueta as etiqueta_metodo
from src.services import finanzas_service, periodo_service, productos_service


# ---- ventas por período -------------------------------------------------

def ventas(desde, hasta, agrupar: str = "dia") -> dict:
    agrupar = agrupar if agrupar in repo.AGRUPACIONES else "dia"
    cur = cursor()
    por_periodo = repo.ventas_por_periodo(cur, agrupar, desde, hasta)
    for fila in por_periodo:
        fila["ticket_promedio"] = round(fila["total"] / fila["ventas"], 2) if fila["ventas"] else 0
    por_metodo = repo.ventas_por_metodo(cur, desde, hasta)
    por_condicion = repo.ventas_por_condicion(cur, desde, hasta)

    def suma(clave):
        return float(sum((Decimal(str(f[clave])) for f in por_periodo), Decimal("0")))

    total, n_ventas = suma("total"), int(suma("ventas"))
    for fila in por_metodo:
        fila["metodo"] = etiqueta_metodo(fila.pop("metodo_pago"))
        fila["porcentaje"] = porcentaje(fila["total"], total)
    for fila in por_condicion:
        fila["condicion"] = "Crédito" if fila["condicion"] == "credito" else "Contado"
        fila["porcentaje"] = porcentaje(fila["total"], total)

    ticket = round(total / n_ventas, 2) if n_ventas else 0
    nombre_grupo = {"dia": "Día", "semana": "Semana (desde)", "mes": "Mes"}[agrupar]
    return reporte(
        "ventas", "Reporte de ventas por período", subtitulo_periodo(desde, hasta),
        [dato("Total vendido", total, "moneda"), dato("Ventas activas", n_ventas, "entero"),
         dato("Ticket promedio", ticket, "moneda"), dato("Descuentos", suma("descuento"), "moneda"),
         dato("Ventas anuladas", int(suma("anuladas")), "entero")],
        [
            tabla(f"Ventas por {nombre_grupo.lower()}", [
                columna("periodo", nombre_grupo, "fecha"), columna("ventas", "Ventas", "entero"),
                columna("anuladas", "Anuladas", "entero"), columna("subtotal", "Subtotal", "moneda"),
                columna("descuento", "Descuento", "moneda"), columna("impuesto", "Impuesto", "moneda"),
                columna("total", "Total", "moneda"), columna("ticket_promedio", "Ticket prom.", "moneda"),
            ], por_periodo, {"periodo": "Total", "ventas": n_ventas, "anuladas": int(suma("anuladas")),
                             "subtotal": suma("subtotal"), "descuento": suma("descuento"),
                             "impuesto": suma("impuesto"), "total": total, "ticket_promedio": ticket}),
            tabla("Por método de pago", [
                columna("metodo", "Método"), columna("ventas", "Ventas", "entero"),
                columna("total", "Total", "moneda"), columna("porcentaje", "% del total", "porcentaje"),
            ], por_metodo),
            tabla("Por condición de pago", [
                columna("condicion", "Condición"), columna("ventas", "Ventas", "entero"),
                columna("total", "Total", "moneda"), columna("porcentaje", "% del total", "porcentaje"),
            ], por_condicion),
        ],
    )


# ---- productos más vendidos ---------------------------------------------

def productos_mas_vendidos(desde, hasta, limite: int = 20) -> dict:
    cur = cursor()
    totales = repo.vendidos_totales(cur, desde, hasta)
    total_unidades, total_importe = int(totales["unidades"]), Decimal(str(totales["importe"]))

    ranking = repo.vendidos_ranking(cur, desde, hasta, limite)
    for pos, fila in enumerate(ranking, 1):
        fila["puesto"] = pos
        fila["porcentaje"] = porcentaje(fila["importe"], total_importe)

    por_categoria = repo.vendidos_por_categoria(cur, desde, hasta)
    for fila in por_categoria:
        fila["porcentaje"] = porcentaje(fila["importe"], total_importe)

    lider = ranking[0]["nombre"] if ranking else "-"
    return reporte(
        "productos-mas-vendidos", "Productos más vendidos", subtitulo_periodo(desde, hasta),
        [dato("Unidades vendidas", total_unidades, "entero"),
         dato("Importe vendido", float(total_importe), "moneda"),
         dato("Productos distintos", sum(f["productos"] for f in por_categoria), "entero"),
         dato("Más vendido", lider)],
        [
            tabla(f"Top {limite} por unidades", [
                columna("puesto", "#", "entero"), columna("codigo", "Código"),
                columna("nombre", "Producto"), columna("categoria", "Categoría"),
                columna("cantidad", "Unidades", "entero"), columna("ventas", "Nº ventas", "entero"),
                columna("importe", "Importe", "moneda"), columna("porcentaje", "% importe", "porcentaje"),
            ], ranking),
            tabla("Por categoría", [
                columna("categoria", "Categoría"), columna("productos", "Productos", "entero"),
                columna("cantidad", "Unidades", "entero"), columna("importe", "Importe", "moneda"),
                columna("porcentaje", "% importe", "porcentaje"),
            ], por_categoria, {"categoria": "Total", "cantidad": total_unidades,
                               "importe": float(total_importe), "porcentaje": 100 if total_importe else 0}),
        ],
    )


# ---- ingresos vs egresos ------------------------------------------------

def _por_origen(grupos: list[dict], total: float) -> list[dict]:
    return [{"origen": g["etiqueta"], "cantidad": g["cantidad"], "total": g["total"],
             "porcentaje": porcentaje(g["total"], total)} for g in grupos]


def ingresos_egresos(desde, hasta) -> dict:
    balance = finanzas_service.balance_periodo(desde, hasta)
    serie = finanzas_service.serie_diaria(desde, hasta)
    acumulado = Decimal("0")
    for fila in serie:
        acumulado += Decimal(str(fila["neto"]))
        fila["acumulado"] = float(acumulado)

    ing, egr = balance["ingresos"]["total"], balance["egresos"]["total"]
    cols_origen = [columna("origen", "Origen"), columna("cantidad", "Movimientos", "entero"),
                   columna("total", "Total", "moneda"), columna("porcentaje", "%", "porcentaje")]
    return reporte(
        "ingresos-egresos", "Ingresos vs egresos", subtitulo_periodo(desde, hasta),
        [dato("Ingresos", ing, "moneda"), dato("Egresos", egr, "moneda"),
         dato("Resultado (flujo de caja)", balance["resultado"], "moneda"),
         dato("Ventas del período", balance["devengado"]["ventas"]["total"], "moneda"),
         dato("Compras del período", balance["devengado"]["compras"]["total"], "moneda"),
         dato("Cuentas por cobrar (hoy)", balance["cuentas_por_cobrar"], "moneda"),
         dato("Cuentas por pagar (hoy)", balance["cuentas_por_pagar"], "moneda")],
        [
            tabla("Movimiento diario", [
                columna("fecha", "Fecha", "fecha"), columna("ingresos", "Ingresos", "moneda"),
                columna("egresos", "Egresos", "moneda"), columna("neto", "Neto", "moneda"),
                columna("acumulado", "Acumulado", "moneda"),
            ], serie, {"fecha": "Total", "ingresos": ing, "egresos": egr,
                       "neto": balance["resultado"], "acumulado": balance["resultado"]}),
            tabla("Ingresos por origen", cols_origen, _por_origen(balance["ingresos"]["por_origen"], ing),
                  {"origen": "Total", "total": ing}),
            tabla("Egresos por origen", cols_origen, _por_origen(balance["egresos"]["por_origen"], egr),
                  {"origen": "Total", "total": egr}),
        ],
    )


# ---- estado de inventario -----------------------------------------------

def inventario() -> dict:
    productos = productos_service.listar_productos()
    costos = repo.ultimo_costo_por_producto(cursor())

    filas, por_categoria = [], {}
    tot = {"stock": 0, "valor_venta": Decimal("0"), "valor_costo": Decimal("0"), "bajo": 0}
    for p in productos:
        costo = costos.get(p["id"])
        valor_venta = Decimal(str(p["precio_unitario"])) * p["stock"]
        valor_costo = Decimal(str(costo)) * p["stock"] if costo is not None else Decimal("0")
        filas.append({
            "codigo": p["codigo"], "nombre": p["nombre"], "categoria": p["categoria"],
            "stock": p["stock"], "umbral": p["umbral"],
            "estado": "Stock bajo" if p["stock_bajo"] else "OK",
            "precio_unitario": p["precio_unitario"], "valor_venta": float(valor_venta),
            "ultimo_costo": costo, "valor_costo": float(valor_costo),
        })
        cat = por_categoria.setdefault(p["categoria"], {
            "categoria": p["categoria"], "productos": 0, "stock": 0, "bajo": 0,
            "valor_venta": Decimal("0"), "valor_costo": Decimal("0")})
        cat["productos"] += 1
        cat["stock"] += p["stock"]
        cat["bajo"] += 1 if p["stock_bajo"] else 0
        cat["valor_venta"] += valor_venta
        cat["valor_costo"] += valor_costo
        tot["stock"] += p["stock"]
        tot["bajo"] += 1 if p["stock_bajo"] else 0
        tot["valor_venta"] += valor_venta
        tot["valor_costo"] += valor_costo

    categorias = [{**c, "valor_venta": float(c["valor_venta"]), "valor_costo": float(c["valor_costo"])}
                  for c in sorted(por_categoria.values(), key=lambda c: -c["valor_venta"])]
    return reporte(
        "inventario", "Estado de inventario",
        f"Situación al {periodo_service.hoy().strftime('%d/%m/%Y')}",
        [dato("Productos activos", len(filas), "entero"), dato("Unidades en stock", tot["stock"], "entero"),
         dato("Valor a precio de venta", float(tot["valor_venta"]), "moneda"),
         dato("Valor a último costo", float(tot["valor_costo"]), "moneda"),
         dato("Productos con stock bajo", tot["bajo"], "entero")],
        [
            tabla("Productos", [
                columna("codigo", "Código"), columna("nombre", "Producto"), columna("categoria", "Categoría"),
                columna("stock", "Stock", "entero"), columna("umbral", "Umbral", "entero"),
                columna("estado", "Estado"), columna("precio_unitario", "Precio", "moneda"),
                columna("valor_venta", "Valor venta", "moneda"), columna("ultimo_costo", "Últ. costo", "moneda"),
                columna("valor_costo", "Valor costo", "moneda"),
            ], filas, {"codigo": "Total", "stock": tot["stock"], "valor_venta": float(tot["valor_venta"]),
                       "valor_costo": float(tot["valor_costo"])}),
            tabla("Por categoría", [
                columna("categoria", "Categoría"), columna("productos", "Productos", "entero"),
                columna("stock", "Unidades", "entero"), columna("bajo", "Con stock bajo", "entero"),
                columna("valor_venta", "Valor venta", "moneda"), columna("valor_costo", "Valor costo", "moneda"),
            ], categorias),
        ],
    )


# ---- exportación --------------------------------------------------------

def exportador(formato: str):
    """Módulo con exportar(reporte) -> bytes, MIME y EXTENSION. ImportError si falta la librería."""
    if formato == "pdf":
        from src.services import exportacion_pdf_service as modulo
    else:
        from src.services import exportacion_excel_service as modulo
    return modulo
