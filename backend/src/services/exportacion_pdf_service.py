"""Exportación de reportes a PDF — RF-10. Trasladado desde reportes_exportacion_pdf.py.

Responsabilidad: convertir cualquier reporte con el formato de
schemas/reporte_schema en un PDF: título, período, indicadores del resumen y cada
tabla con encabezado repetido en cada página, filas alternadas, totales y
número de página. Usa orientación horizontal si alguna tabla es ancha.
Requiere fpdf2 (fuentes base: el texto se normaliza a Latin-1).
"""
from fpdf import FPDF

from src.schemas.reporte_schema import formatear

MIME = "application/pdf"
EXTENSION = "pdf"

_NUMERICOS = ("moneda", "entero", "porcentaje")
_REEMPLAZOS = {"—": "-", "–": "-", "→": "->", "º": "o", "“": '"', "”": '"', "’": "'", "…": "..."}


def _t(texto) -> str:
    texto = str(texto)
    for original, nuevo in _REEMPLAZOS.items():
        texto = texto.replace(original, nuevo)
    return texto.encode("latin-1", "replace").decode("latin-1")


class _Documento(FPDF):
    def __init__(self, titulo: str, orientacion: str):
        super().__init__(orientation=orientacion, unit="mm", format="A4")
        self.titulo = titulo
        self.set_auto_page_break(auto=True, margin=15)
        self.set_margins(12, 12, 12)

    def footer(self):
        self.set_y(-10)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(120)
        self.cell(0, 5, _t(f"{self.titulo} - página {self.page_no()}/{{nb}}"), align="C")


def _anchos(pdf: FPDF, tabla: dict) -> list[float]:
    disponible = pdf.w - pdf.l_margin - pdf.r_margin
    pesos = []
    for col in tabla["columnas"]:
        largo = max([len(col["titulo"])] + [len(formatear(f.get(col["clave"]), col["formato"]))
                                            for f in tabla["filas"][:200]])
        pesos.append(min(max(largo, 4), 40))
    total = sum(pesos) or 1
    return [disponible * p / total for p in pesos]


def _encabezado_tabla(pdf: FPDF, tabla: dict, anchos: list[float]):
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(31, 78, 121)
    pdf.set_text_color(255)
    for col, ancho in zip(tabla["columnas"], anchos):
        pdf.cell(ancho, 6, _t(col["titulo"]), border=0, align="C", fill=True)
    pdf.ln()
    pdf.set_text_color(0)


def _fila(pdf: FPDF, tabla: dict, anchos: list[float], fila: dict, estilo: str, relleno):
    pdf.set_font("Helvetica", estilo, 8)
    if relleno:
        pdf.set_fill_color(*relleno)
    for col, ancho in zip(tabla["columnas"], anchos):
        valor = fila.get(col["clave"])
        texto = valor if isinstance(valor, str) and col["formato"] in _NUMERICOS else formatear(valor, col["formato"])
        if valor is None and estilo == "B":
            texto = ""
        texto = _t(texto)
        while pdf.get_string_width(texto) > ancho - 1.5 and len(texto) > 1:
            texto = texto[:-2] + "."
        alineacion = "R" if col["formato"] in _NUMERICOS else "L"
        pdf.cell(ancho, 5.5, texto, border=0, align=alineacion, fill=bool(relleno))
    pdf.ln()


def exportar(reporte: dict) -> bytes:
    ancha = any(len(t["columnas"]) > 6 for t in reporte["tablas"])
    pdf = _Documento(reporte["titulo"], "L" if ancha else "P")
    pdf.alias_nb_pages()
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(0, 8, _t(reporte["titulo"]), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(90)
    pdf.cell(0, 5, _t(f"{reporte['subtitulo']}   ·   Generado: {reporte['generado_en']}"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.ln(3)

    # Indicadores en dos columnas
    ancho = (pdf.w - pdf.l_margin - pdf.r_margin) / 2
    for i, d in enumerate(reporte["resumen"]):
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(ancho * 0.6, 6, _t(d["etiqueta"]), border="B")
        pdf.set_font("Helvetica", "B", 9)
        pdf.cell(ancho * 0.4, 6, _t(formatear(d["valor"], d["formato"])), border="B", align="R")
        if i % 2 == 1:
            pdf.ln()
    if len(reporte["resumen"]) % 2 == 1:
        pdf.ln()

    for t in reporte["tablas"]:
        pdf.ln(5)
        if pdf.get_y() > pdf.h - 40:
            pdf.add_page()
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(0, 7, _t(t["titulo"]), new_x="LMARGIN", new_y="NEXT")
        anchos = _anchos(pdf, t)
        _encabezado_tabla(pdf, t, anchos)
        if not t["filas"]:
            pdf.set_font("Helvetica", "I", 8)
            pdf.cell(0, 6, "Sin datos en el período.", new_x="LMARGIN", new_y="NEXT")
        for n, fila in enumerate(t["filas"]):
            if pdf.get_y() > pdf.h - 20:
                pdf.add_page()
                _encabezado_tabla(pdf, t, anchos)
            _fila(pdf, t, anchos, fila, "", (242, 246, 250) if n % 2 else None)
        if t.get("totales"):
            _fila(pdf, t, anchos, t["totales"], "B", (221, 235, 247))

    return bytes(pdf.output())
