"""Constantes y validación de entrada de finanzas (RF-09).

Trasladado desde finanzas_validaciones.py, más las constantes de
finanzas_modelo.py (tipos y categorías) y las etiquetas de orígenes de
finanzas_ingresos.py / finanzas_egresos.py. No accede a BD.
"""
from src.schemas.comun_schema import es_entero, es_numero, fecha_iso, texto, validar_largo
from src.schemas.venta_schema import METODOS_PAGO

MONTO_MAXIMO = 9_999_999.99

TIPOS_MOVIMIENTO = ("ingreso", "egreso")

CATEGORIAS = {
    "ingreso": ("aporte_capital", "prestamo_recibido", "propinas", "servicios_extra", "otros_ingresos"),
    "egreso": ("alquiler", "servicios_basicos", "sueldos", "impuestos", "mantenimiento",
               "transporte", "marketing", "insumos_menores", "otros_egresos"),
}

ORIGENES_INGRESO = {"venta": "Ventas al contado", "cobro_cliente": "Cobros a clientes",
                    "manual": "Otros ingresos"}
ORIGENES_EGRESO = {"compra": "Compras al contado", "pago_proveedor": "Pagos a proveedores",
                   "manual": "Otros egresos"}


def _monto(valor, campo: str, permitir_cero: bool = False) -> tuple[str | None, float]:
    if not es_numero(valor) or valor < 0 or (valor == 0 and not permitir_cero):
        return f"'{campo}' debe ser un número {'>= 0' if permitir_cero else 'mayor a 0'}.", 0.0
    if valor > MONTO_MAXIMO:
        return f"'{campo}' supera el máximo permitido.", 0.0
    return None, round(float(valor), 2)


def _metodo(data: dict) -> tuple[str | None, str]:
    metodo = texto(data, "metodo_pago")
    if metodo not in METODOS_PAGO:
        return f"Método de pago inválido. Opciones: {', '.join(METODOS_PAGO)}.", ""
    return None, metodo


def _notas(data: dict, campo: str = "notas") -> tuple[str | None, str]:
    valor = texto(data, campo)
    return validar_largo(valor, campo, 300), valor


def validar_movimiento(data: dict, tipo: str) -> tuple[str | None, dict]:
    """Ingreso/egreso manual: {categoria, concepto, monto, metodo_pago, fecha?, notas?}."""
    categoria = texto(data, "categoria")
    if categoria not in CATEGORIAS[tipo]:
        return f"Categoría inválida. Opciones: {', '.join(CATEGORIAS[tipo])}.", {}
    concepto = texto(data, "concepto")
    err = validar_largo(concepto, "concepto", 150, obligatorio=True)
    if err:
        return err, {}
    err, monto = _monto(data.get("monto"), "monto")
    if err:
        return err, {}
    err, metodo = _metodo(data)
    if err:
        return err, {}
    fecha = None
    if data.get("fecha"):
        fecha = fecha_iso(data.get("fecha"))
        if fecha is None:
            return "'fecha' debe tener el formato AAAA-MM-DD.", {}
    err, notas = _notas(data)
    if err:
        return err, {}
    return None, {"categoria": categoria, "concepto": concepto, "monto": monto,
                  "metodo_pago": metodo, "fecha": fecha, "notas": notas}


def validar_pago_proveedor(data: dict) -> tuple[str | None, dict]:
    compra_id = data.get("compra_id")
    if not es_entero(compra_id) or compra_id <= 0:
        return "Selecciona la compra a pagar ('compra_id').", {}
    err, monto = _monto(data.get("monto"), "monto")
    if err:
        return err, {}
    err, metodo = _metodo(data)
    if err:
        return err, {}
    err, notas = _notas(data)
    if err:
        return err, {}
    return None, {"compra_id": int(compra_id), "monto": monto, "metodo_pago": metodo, "notas": notas}


def validar_apertura(data: dict) -> tuple[str | None, dict]:
    err, monto = _monto(data.get("monto_apertura", 0), "monto_apertura", permitir_cero=True)
    if err:
        return err, {}
    err, notas = _notas(data)
    if err:
        return err, {}
    return None, {"monto_apertura": monto, "notas": notas}


def validar_cierre(data: dict) -> tuple[str | None, dict]:
    err, monto = _monto(data.get("monto_contado"), "monto_contado", permitir_cero=True)
    if err:
        return err, {}
    fecha = None
    if data.get("fecha"):
        fecha = fecha_iso(data.get("fecha"))
        if fecha is None:
            return "'fecha' debe tener el formato AAAA-MM-DD.", {}
    err, notas = _notas(data)
    if err:
        return err, {}
    return None, {"monto_contado": monto, "fecha": fecha, "notas": notas}


def validar_anulacion(data: dict) -> tuple[str | None, str]:
    motivo = texto(data, "motivo")
    return validar_largo(motivo, "motivo", 200, obligatorio=True), motivo
