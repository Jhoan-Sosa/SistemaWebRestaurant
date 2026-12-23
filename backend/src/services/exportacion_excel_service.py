"""Exportación de reportes a Excel (.xlsx) — RF-10. Trasladado desde reportes_exportacion_excel.py.

Responsabilidad: convertir cualquier reporte con el formato de
schemas/reporte_schema en un libro Excel: hoja "Resumen" con los indicadores y una
hoja por tabla, con encabezados, formatos numéricos reales (moneda, entero,
porcentaje, fecha) y fila de totales. Requiere openpyxl.
"""
import io
import re
from datetime import date

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
EXTENSION = "xlsx"

_FORMATO_NUMERO = {"moneda": '"S/ "#,##0.00', "entero": "#,##0", "porcentaje": "0.00%",
                   "fecha": "DD/MM/YYYY"}
_ENCABEZADO = PatternFill("solid", fgColor="1F4E79")
_TOTALES = PatternFill("solid", fgColor="DDEBF7")


def _valor(valor, formato: str):
    if valor is None or valor == "":
        return None
    if formato == "porcentaje" and isinstance(valor, (int, float)):
        return valor / 100
    if formato == "fecha" and isinstance(valor, str):
        try:
            return date.fromisoformat(valor[:10])
        except ValueError:
            return valor
    return valor


def _escribir(celda, valor, formato: str):
    celda.value = _valor(valor, formato)
    if formato in _FORMATO_NUMERO and not isinstance(celda.value, str):
        celda.number_format = _FORMATO_NUMERO[formato]


def _nombre_hoja(titulo: str, usados: set) -> str:
    base = re.sub(r"[\[\]:*?/\\]", "", titulo)[:28] or "Tabla"
    nombre, n = base, 2
    while nombre in usados:
        nombre, n = f"{base[:25]} {n}", n + 1
    usados.add(nombre)
    return nombre


def _ajustar_anchos(hoja):
    for col in hoja.columns:
        largo = max((len(str(c.value)) for c in col if c.value is not None), default=8)
        hoja.column_dimensions[get_column_letter(col[0].column)].width = min(max(largo + 2, 10), 50)


def exportar(reporte: dict) -> bytes:
    libro = Workbook()
    hoja = libro.active
    hoja.title = "Resumen"
    hoja["A1"] = reporte["titulo"]
    hoja["A1"].font = Font(bold=True, size=14)
    hoja["A2"] = reporte["subtitulo"]
    hoja["A3"] = f"Generado: {reporte['generado_en']}"
    for i, d in enumerate(reporte["resumen"], start=5):
        hoja.cell(row=i, column=1, value=d["etiqueta"]).font = Font(bold=True)
        _escribir(hoja.cell(row=i, column=2), d["valor"], d["formato"])
    _ajustar_anchos(hoja)

    usados = {"Resumen"}
    for t in reporte["tablas"]:
        hoja = libro.create_sheet(_nombre_hoja(t["titulo"], usados))
        hoja.cell(row=1, column=1, value=t["titulo"]).font = Font(bold=True, size=12)
        for j, col in enumerate(t["columnas"], start=1):
            celda = hoja.cell(row=3, column=j, value=col["titulo"])
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = _ENCABEZADO
            celda.alignment = Alignment(horizontal="center")
        fila_n = 4
        for fila in t["filas"]:
            for j, col in enumerate(t["columnas"], start=1):
                _escribir(hoja.cell(row=fila_n, column=j), fila.get(col["clave"]), col["formato"])
            fila_n += 1
        if not t["filas"]:
            hoja.cell(row=fila_n, column=1, value="Sin datos en el período.")
            fila_n += 1
        if t.get("totales"):
            for j, col in enumerate(t["columnas"], start=1):
                valor = t["totales"].get(col["clave"])
                celda = hoja.cell(row=fila_n, column=j)
                if isinstance(valor, str):
                    celda.value = valor
                else:
                    _escribir(celda, valor, col["formato"])
                celda.font = Font(bold=True)
                celda.fill = _TOTALES
        hoja.freeze_panes = "A4"
        _ajustar_anchos(hoja)

    salida = io.BytesIO()
    libro.save(salida)
    return salida.getvalue()
