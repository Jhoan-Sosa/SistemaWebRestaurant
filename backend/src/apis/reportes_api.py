"""Endpoints REST de reportes (RF-10). Trasladado desde reportes_rutas.py.

Publica el catálogo de reportes y genera cada uno en JSON (para verlo en
pantalla) o como archivo PDF/Excel. Sólo lectura (GET) con sesión obligatoria.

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

from src.apis.api_utilidades import entero_query, periodo_query
from src.schemas.reporte_schema import CATALOGO, FORMATOS_SALIDA
from src.security.dependencies import login_requerido
from src.services import reportes_service

log = logging.getLogger(__name__)
reportes_bp = Blueprint("reportes", __name__)


def _generar(tipo: str) -> dict:
    """LookupError si el tipo no existe; ValueError si el período es inválido."""
    if tipo == "inventario":
        return reportes_service.inventario()
    desde, hasta = periodo_query()
    if tipo == "ventas":
        return reportes_service.ventas(desde, hasta, request.args.get("agrupar", "dia"))
    if tipo == "productos-mas-vendidos":
        return reportes_service.productos_mas_vendidos(
            desde, hasta, entero_query("limite", 20, minimo=1, maximo=100))
    if tipo == "ingresos-egresos":
        return reportes_service.ingresos_egresos(desde, hasta)
    raise LookupError("Reporte no encontrado.")


@reportes_bp.route("/api/reportes")
@login_requerido
def reportes_catalogo():
    return jsonify(CATALOGO)


@reportes_bp.route("/api/reportes/<tipo>")
@login_requerido
def reportes_generar(tipo):
    formato = (request.args.get("formato") or "json").lower()
    if formato not in FORMATOS_SALIDA:
        return jsonify({"error": "Formato inválido. Opciones: json, pdf, excel."}), 422
    try:
        datos = _generar(tipo)
    except LookupError as e:
        return jsonify({"error": str(e)}), 404
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    if formato == "json":
        return jsonify(datos)

    try:
        modulo = reportes_service.exportador(formato)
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
