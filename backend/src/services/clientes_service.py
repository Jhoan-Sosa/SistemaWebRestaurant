"""Lógica de negocio de clientes, saldo y abonos (RF-07).

Trasladado desde clientes_consulta.py, clientes_registro.py,
clientes_actualizacion.py, clientes_eliminacion.py, clientes_saldo.py y
clientes_ventas.py (vincular_venta_cliente, info_anulacion_cliente).

Reglas:
  - El saldo NO se almacena: se calcula desde ventas + pagos.
      saldo de una venta a crédito = ventas.total − Σ pagos_clientes.monto
      saldo del cliente            = Σ saldo de sus ventas ACTIVAS a crédito
    Las ventas al contado tienen saldo 0; una venta anulada deja de sumar.
  - Edición parcial: se valida el resultado final (actual + cambios) para no
    dejar al cliente sin teléfono ni email.
  - Baja lógica, y sólo con saldo 0 (no se pierden deudas por cobrar).
  - Abonos: bloquean la fila del cliente (FOR UPDATE) para que dos abonos
    simultáneos no superen el saldo; sin venta_id se reparten de la venta más
    antigua a la más reciente.
  - Venta a crédito: el pago inicial debe ser menor que el total.
"""
from decimal import Decimal

from src.repository import clientes_repository as repo
from src.repository.base_repository import ErrorDuplicado, cursor, filas_a_lista, transaccion
from src.schemas.cliente_schema import validar_cliente


# ---- consultas ----------------------------------------------------------

def listar_clientes(buscar: str | None = None, incluir_inactivos: bool = False,
                    solo_con_saldo: bool = False) -> list[dict]:
    return repo.listar(cursor(), buscar, incluir_inactivos, solo_con_saldo)


def obtener_cliente(cliente_id: int) -> dict | None:
    return repo.obtener(cursor(), cliente_id)


def obtener_cliente_con_resumen(cliente_id: int) -> dict | None:
    cur = cursor()
    cliente = repo.obtener(cur, cliente_id)
    if cliente:
        cliente["resumen"] = repo.resumen_historial(cur, cliente_id)
    return cliente


def historial(cliente_id: int, limit: int = 100, offset: int = 0) -> dict:
    cur = cursor()
    return {
        "resumen": repo.resumen_historial(cur, cliente_id),
        "ventas": repo.historial_compras(cur, cliente_id, limit, offset),
    }


def _resumen_saldo(cur, cliente_id: int) -> dict:
    pendientes = repo.ventas_pendientes(cur, cliente_id)
    saldo = sum((Decimal(p["saldo"]) for p in pendientes), Decimal("0"))
    return {
        "cliente_id": cliente_id,
        "saldo_pendiente": float(saldo),
        "ventas_pendientes": filas_a_lista(pendientes),
    }


def resumen_saldo(cliente_id: int) -> dict:
    return _resumen_saldo(cursor(), cliente_id)


def listar_pagos(cliente_id: int) -> list[dict]:
    return repo.listar_pagos(cursor(), cliente_id)


def saldo_total_por_cobrar(cur) -> float:
    """KPI 'Por cobrar' del panel."""
    return repo.total_por_cobrar(cur)


# ---- alta, edición, baja ------------------------------------------------

def crear_cliente(usuario_id: int, datos: dict) -> dict:
    with transaccion() as cur:
        try:
            cliente_id = repo.insertar(cur, usuario_id, datos)
        except ErrorDuplicado:
            raise ValueError(
                f"Ya existe un cliente con {datos['tipo_documento']} {datos['numero_documento']}."
            )
    return {"id": cliente_id}


def actualizar_cliente(cliente_id: int, data: dict) -> dict | None:
    """Valida el resultado final, guarda y devuelve el cliente actualizado."""
    with transaccion() as cur:
        actual = repo.bloquear_para_edicion(cur, cliente_id)
        if not actual:
            raise LookupError("Cliente no encontrado.")
        if not actual["activo"]:
            raise ValueError("El cliente está dado de baja; no se puede editar.")

        error, datos = validar_cliente(data, actual=dict(actual))
        if error:
            raise ValueError(error)
        try:
            repo.actualizar(cur, cliente_id, datos)
        except ErrorDuplicado:
            raise ValueError(
                f"Ya existe otro cliente con {datos['tipo_documento']} {datos['numero_documento']}."
            )
    return obtener_cliente(cliente_id)


def eliminar_cliente(cliente_id: int) -> dict:
    with transaccion() as cur:
        fila = repo.bloquear_estado(cur, cliente_id)
        if not fila:
            raise LookupError("Cliente no encontrado.")
        if not fila["activo"]:
            raise ValueError("El cliente ya estaba dado de baja.")

        saldo = Decimal(str(_resumen_saldo(cur, cliente_id)["saldo_pendiente"]))
        if saldo > 0:
            raise ValueError(
                f"No se puede dar de baja: el cliente tiene un saldo pendiente de S/ {saldo:.2f}."
            )
        repo.dar_de_baja(cur, cliente_id)
    return {"id": cliente_id, "nombre": fila["nombre"]}


def reactivar_cliente(cliente_id: int) -> dict:
    with transaccion() as cur:
        fila = repo.reactivar(cur, cliente_id)
        if not fila:
            raise LookupError("Cliente no encontrado.")
    return {"id": cliente_id, "nombre": fila["nombre"]}


# ---- abonos -------------------------------------------------------------

def registrar_abono(usuario_id: int, cliente_id: int, datos: dict) -> dict:
    """Con venta_id se aplica a esa venta; sin venta_id se reparte entre las
    pendientes (más antigua primero). El monto no puede superar el saldo."""
    with transaccion() as cur:
        if not repo.bloquear_id(cur, cliente_id):
            raise LookupError("Cliente no encontrado.")

        pendientes = repo.ventas_pendientes(cur, cliente_id)
        if datos.get("venta_id"):
            pendientes = [p for p in pendientes if p["venta_id"] == datos["venta_id"]]
            if not pendientes:
                raise ValueError("La venta indicada no tiene saldo pendiente para este cliente.")

        saldo = sum((Decimal(p["saldo"]) for p in pendientes), Decimal("0"))
        restante = Decimal(str(datos["monto"]))
        if saldo <= 0:
            raise ValueError("El cliente no tiene saldo pendiente.")
        if restante > saldo:
            raise ValueError(f"El monto supera el saldo pendiente (S/ {saldo:.2f}).")

        aplicados = []
        for p in pendientes:
            if restante <= 0:
                break
            aplicar = min(restante, Decimal(p["saldo"]))
            pago_id = repo.insertar_pago(cur, cliente_id, p["venta_id"], aplicar,
                                         datos["metodo_pago"], "abono", usuario_id,
                                         datos.get("notas", ""))
            aplicados.append({"pago_id": pago_id, "venta_id": p["venta_id"],
                              "numero": p["numero"], "monto": float(aplicar)})
            restante -= aplicar

    return {"ok": True, "aplicado": aplicados,
            "saldo_restante": float(saldo - Decimal(str(datos["monto"])))}


# ---- integración con ventas (dentro de la transacción de la venta) ------

def vincular_venta_cliente(cur, venta_id: int, total: float, data: dict,
                           usuario_id: int) -> dict | None:
    """Registra el vínculo y el pago inicial (sin commit). ValueError si el cliente no es válido."""
    cliente_id = data.get("cliente_id")
    if cliente_id is None:
        return None
    cliente_id = int(cliente_id)
    condicion = data.get("condicion_pago", "contado") or "contado"

    cliente = repo.bloquear_estado(cur, cliente_id)
    if not cliente:
        raise ValueError("El cliente seleccionado no existe.")
    if not cliente["activo"]:
        raise ValueError(f"El cliente '{cliente['nombre']}' está dado de baja.")

    repo.vincular_venta(cur, venta_id, cliente_id, condicion)

    total_dec = Decimal(str(total))
    pagado = total_dec
    if condicion == "credito":
        inicial = Decimal(str(data.get("monto_inicial", 0) or 0)).quantize(Decimal("0.01"))
        if inicial >= total_dec and total_dec > 0:
            raise ValueError("El pago inicial cubre el total: registra la venta al contado.")
        if inicial > 0:
            repo.insertar_pago(cur, cliente_id, venta_id, inicial, data["metodo_pago"],
                               "inicial", usuario_id, "Pago inicial de la venta")
        pagado = inicial

    return {
        "cliente_id": cliente_id,
        "cliente_nombre": cliente["nombre"],
        "condicion_pago": condicion,
        "pagado": float(pagado),
        "saldo": float(total_dec - pagado),
    }


def info_anulacion_cliente(cur, venta_id: int) -> dict | None:
    """Datos del cliente de una venta que se anula (None si era anónima)."""
    fila = repo.cliente_de_venta(cur, venta_id)
    if not fila:
        return None
    return {
        "cliente_id": fila["cliente_id"],
        "cliente_nombre": fila["cliente_nombre"],
        "condicion_pago": fila["condicion_pago"],
        # Pagos ya recibidos de una venta a crédito anulada → devolver al cliente
        "pagos_a_devolver": float(fila["pagado"]) if fila["condicion_pago"] == "credito" else None,
    }
