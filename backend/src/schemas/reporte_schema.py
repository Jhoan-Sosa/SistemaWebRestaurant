"""Formato común de los reportes (RF-10). Trasladado desde reportes_formato.py.

Responsabilidad: definir la estructura única que devuelven todos los reportes,
para que la vista Angular, la exportación PDF y la exportación Excel funcionen
con cualquier reporte sin código específico:

  {
    "tipo", "titulo", "subtitulo", "generado_en",
    "resumen": [{"etiqueta", "valor", "formato"}],
    "tablas":  [{"titulo", "columnas": [{"clave", "titulo", "formato"}],
                 "filas": [{clave: valor}], "totales": {clave: valor} | None}]
  }

Formatos de valor: texto, entero, moneda, porcentaje (0–100), fecha (AAAA-MM-DD).
También contiene CATALOGO (reportes disponibles) y FORMATOS_SALIDA. No accede a BD.
"""
from datetime import date, datetime
from decimal import Decimal

FORMATOS = ("texto", "entero", "moneda", "porcentaje", "fecha")
FORMATOS_SALIDA = ("json", "pdf", "excel")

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


def columna(clave: str, titulo: str, formato: str = "texto") -> dict:
    return {"clave": clave, "titulo": titulo, "formato": formato}


def dato(etiqueta: str, valor, formato: str = "texto") -> dict:
    return {"etiqueta": etiqueta, "valor": valor, "formato": formato}


def tabla(titulo: str, columnas: list[dict], filas: list[dict], totales: dict | None = None) -> dict:
    return {"titulo": titulo, "columnas": columnas, "filas": filas, "totales": totales}


def reporte(tipo: str, titulo: str, subtitulo: str, resumen: list[dict], tablas: list[dict]) -> dict:
    return {"tipo": tipo, "titulo": titulo, "subtitulo": subtitulo,
            "generado_en": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "resumen": resumen, "tablas": tablas}


def subtitulo_periodo(desde: date, hasta: date) -> str:
    return f"Período: {desde.strftime('%d/%m/%Y')} al {hasta.strftime('%d/%m/%Y')}"


def porcentaje(parte, total) -> float:
    total = Decimal(str(total or 0))
    return round(float(Decimal(str(parte or 0)) * 100 / total), 2) if total else 0.0


def formatear(valor, formato: str) -> str:
    """Texto legible de un valor (lo usa la exportación PDF)."""
    if valor is None or valor == "":
        return "-"
    if formato == "moneda":
        return f"S/ {float(valor):,.2f}"
    if formato == "entero":
        return f"{int(round(float(valor))):,}"
    if formato == "porcentaje":
        return f"{float(valor):.2f} %"
    if formato == "fecha":
        texto = str(valor)[:10]
        try:
            return date.fromisoformat(texto).strftime("%d/%m/%Y")
        except ValueError:
            return texto
    return str(valor)
