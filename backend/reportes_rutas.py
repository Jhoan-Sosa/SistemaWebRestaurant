"""Endpoints REST para RF-10: Generación de reportes.

Responsabilidad: Blueprint 'reportes'. Publica el catálogo de reportes y
genera cada uno en JSON (para verlo en pantalla) o como archivo PDF/Excel.
Sólo lectura (GET) con sesión obligatoria (@login_requerido).

  GET /api/reportes                    catálogo de reportes disponibles
  GET /api/reportes/<tipo>             ?desde= &hasta= &formato=json|pdf|excel
        tipo = ventas                  (+ &agrupar=dia|semana|mes)
               productos-mas-vendidos  (+ &limite=1..100)
               ingresos-egresos
               inventario              (no usa período: situación actual)
"""
import io
import logging
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file

from auth import login_requerido
from db import get_db
from fechas_periodo import leer_periodo
from rutas_utilidades import entero_query
import reportes_estado_inventario
import reportes_ingresos_vs_egresos
import reportes_productos_mas_vendidos
import reportes_ventas_periodo

log = logging.getLogger(__name__)
reportes_bp = Blueprint("reportes", __name__)

CATALOGO = [
    {"tipo": "ventas", "nombre": "Ventas por período", "usa_periodo": True,
     "descripcion": "Totales por día/semana/mes, por método y condición de pago."},
    {"tipo": "productos-mas-vendidos", "nombre": "Productos más vendidos", "usa_periodo": True,
     "descripcion": "Ranking por unidades vendidas y resumen por categoría."},
    {"tipo": "ingresos-egresos", "nombre": "Ingresos vs egresos", "usa_periodo": True,
     "descripcion": "Flujo de caja diario, acumulado y desglose por origen."},
    {"tipo": "inventario", "nombre": "Estado de inventario", "usa_periodo": False,
     "descripcion": "Stock actual, alertas y valorización por producto y categoría."},
]


def _generar(tipo: str, cur):
    if tipo == "inventario":
        return reportes_estado_inventario.generar(cur)
    desde, hasta = leer_periodo(cur)
    if tipo == "ventas":
        return reportes_ventas_periodo.generar(cur, desde, hasta, request.args.get("agrupar", "dia"))
    if tipo == "productos-mas-vendidos":
        return reportes_productos_mas_vendidos.generar(
            cur, desde, hasta, entero_query("limite", 20, minimo=1, maximo=100))
    if tipo == "ingresos-egresos":
        return reportes_ingresos_vs_egresos.generar(cur, desde, hasta)
    raise LookupError("Reporte no encontrado.")


def _exportador(formato: str):
    """Importación diferida: si falta la librería, sólo falla la exportación."""
    if formato == "pdf":
        import reportes_exportacion_pdf as modulo
    else:
        import reportes_exportacion_excel as modulo
    return modulo


@reportes_bp.route("/api/reportes")
@login_requerido
def reportes_catalogo():
    return jsonify(CATALOGO)


@reportes_bp.route("/api/reportes/<tipo>")
@login_requerido
def reportes_generar(tipo):
    formato = (request.args.get("formato") or "json").lower()
    if formato not in ("json", "pdf", "excel"):
        return jsonify({"error": "Formato inválido. Opciones: json, pdf, excel."}), 422
    try:
        datos = _generar(tipo, get_db().cursor())
    except LookupError as e:
        return jsonify({"error": str(e)}), 404
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    if formato == "json":
        return jsonify(datos)

    try:
        modulo = _exportador(formato)
        contenido = modulo.exportar(datos)
    except ImportError:
        log.exception("Falta la librería de exportación")
        return jsonify({"error": "Exportación no disponible: instala las dependencias "
                                 "(pip install -r requirements.txt)."}), 501
    except Exception:
        log.exception("Error al exportar el reporte")
        return jsonify({"error": "Error interno al exportar el reporte."}), 500

    # tipo ya fue validado por _generar; el nombre no incluye texto libre del usuario
    nombre = f"reporte_{tipo}_{datetime.now():%Y%m%d_%H%M}.{modulo.EXTENSION}"
    return send_file(io.BytesIO(contenido), mimetype=modulo.MIME, as_attachment=True,
                     download_name=nombre)
