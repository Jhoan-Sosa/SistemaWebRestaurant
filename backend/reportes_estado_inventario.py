"""Reporte: Estado de inventario (RF-10).

Responsabilidad: foto actual del inventario activo: stock, umbral, alerta de
stock bajo, valorización a precio de venta y a último costo de compra, y
resumen por categoría. Reutiliza productos_consulta.listar_productos (mismo
criterio de stock bajo que el módulo de inventario).
"""
from decimal import Decimal

from fechas_periodo import hoy_local
from productos_consulta import listar_productos
from reportes_formato import columna, dato, reporte, tabla


def _ultimo_costo(cur) -> dict[int, float]:
    cur.execute("""
        SELECT DISTINCT ON (d.producto_id) d.producto_id, d.costo_unitario
        FROM detalle_compras d JOIN compras c ON c.id = d.compra_id
        ORDER BY d.producto_id, c.fecha DESC, d.id DESC
    """)
    return {f["producto_id"]: float(f["costo_unitario"]) for f in cur.fetchall()}


def generar(cur) -> dict:
    productos = listar_productos(cur)
    costos = _ultimo_costo(cur)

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
        "inventario", "Estado de inventario", f"Situación al {hoy_local(cur).strftime('%d/%m/%Y')}",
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
