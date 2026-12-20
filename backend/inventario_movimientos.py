"""Movimientos de inventario (entradas y salidas de stock) — kardex.

Responsabilidad: ÚNICO punto que modifica productos.stock. Cada cambio de
stock queda registrado en movimientos_inventario con stock anterior/nuevo,
motivo, usuario y referencia al documento de origen (venta, compra…).

Las funciones registrar_entrada / registrar_salida reciben un cursor y operan
dentro de la transacción del llamador (no hacen commit). Así una venta, una
compra o un alta de producto y su movimiento se confirman o revierten juntos.

El UPDATE … RETURNING es atómico: dos ventas concurrentes no pueden dejar el
stock negativo (la salida sólo se aplica si stock >= cantidad).
"""
from serializacion_json import filas_a_lista

TIPOS = ("entrada", "salida")

# Motivos automáticos (los genera el sistema) y manuales (los elige el usuario)
MOTIVO_STOCK_INICIAL = "stock_inicial"
MOTIVO_VENTA = "venta"
MOTIVO_ANULACION_VENTA = "anulacion_venta"
MOTIVO_COMPRA = "compra"
MOTIVO_AJUSTE = "ajuste_manual"

MOTIVOS_MANUALES = (MOTIVO_AJUSTE, "merma", "consumo_interno", "devolucion")
MOTIVOS = (MOTIVO_STOCK_INICIAL, MOTIVO_VENTA, MOTIVO_ANULACION_VENTA,
           MOTIVO_COMPRA, *MOTIVOS_MANUALES)


def _insertar_movimiento(cur, producto_id, tipo, motivo, cantidad, stock_nuevo,
                         usuario_id, referencia_tipo, referencia_id, notas) -> int:
    stock_anterior = stock_nuevo - cantidad if tipo == "entrada" else stock_nuevo + cantidad
    cur.execute(
        """INSERT INTO movimientos_inventario
               (producto_id, tipo, motivo, cantidad, stock_anterior, stock_nuevo,
                referencia_tipo, referencia_id, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
           RETURNING id""",
        (producto_id, tipo, motivo, cantidad, stock_anterior, stock_nuevo,
         referencia_tipo, referencia_id, usuario_id, notas or ""),
    )
    return cur.fetchone()["id"]


def registrar_entrada(cur, producto_id: int, cantidad: int, motivo: str,
                      usuario_id: int | None, referencia_tipo: str | None = None,
                      referencia_id: int | None = None, notas: str = "") -> dict:
    """Suma stock y registra el movimiento. Lanza ValueError si el producto no existe."""
    cur.execute(
        """UPDATE productos SET stock = stock + %s, actualizado_en = NOW()
           WHERE id = %s RETURNING stock, nombre""",
        (cantidad, producto_id),
    )
    fila = cur.fetchone()
    if not fila:
        raise ValueError(f"Producto ID {producto_id} no encontrado.")
    mov_id = _insertar_movimiento(cur, producto_id, "entrada", motivo, cantidad,
                                  fila["stock"], usuario_id, referencia_tipo,
                                  referencia_id, notas)
    return {"movimiento_id": mov_id, "producto_id": producto_id, "stock": fila["stock"]}


def registrar_salida(cur, producto_id: int, cantidad: int, motivo: str,
                     usuario_id: int | None, referencia_tipo: str | None = None,
                     referencia_id: int | None = None, notas: str = "") -> dict:
    """Resta stock (sólo si alcanza) y registra el movimiento. Lanza ValueError si no alcanza."""
    cur.execute(
        """UPDATE productos SET stock = stock - %s, actualizado_en = NOW()
           WHERE id = %s AND stock >= %s RETURNING stock""",
        (cantidad, producto_id, cantidad),
    )
    fila = cur.fetchone()
    if not fila:
        cur.execute("SELECT nombre, stock FROM productos WHERE id = %s", (producto_id,))
        prod = cur.fetchone()
        if not prod:
            raise ValueError(f"Producto ID {producto_id} no encontrado.")
        raise ValueError(
            f"Stock insuficiente para '{prod['nombre']}': "
            f"disponible {prod['stock']}, solicitado {cantidad}."
        )
    mov_id = _insertar_movimiento(cur, producto_id, "salida", motivo, cantidad,
                                  fila["stock"], usuario_id, referencia_tipo,
                                  referencia_id, notas)
    return {"movimiento_id": mov_id, "producto_id": producto_id, "stock": fila["stock"]}


def registrar_movimiento_manual(db, usuario_id: int, datos: dict) -> dict:
    """Entrada/salida manual (ajuste, merma, consumo interno, devolución). Hace commit."""
    cur = db.cursor()
    cur.execute("SELECT activo FROM productos WHERE id = %s", (datos["producto_id"],))
    prod = cur.fetchone()
    if not prod:
        raise ValueError("Producto no encontrado.")
    if not prod["activo"]:
        raise ValueError("El producto está dado de baja.")
    registrar = registrar_entrada if datos["tipo"] == "entrada" else registrar_salida
    resultado = registrar(cur, datos["producto_id"], datos["cantidad"], datos["motivo"],
                          usuario_id, notas=datos.get("notas", ""))
    db.commit()
    return resultado


def listar_movimientos(cur, producto_id: int | None = None, tipo: str | None = None,
                       motivo: str | None = None, limit: int = 100, offset: int = 0) -> list[dict]:
    """Historial de movimientos, del más reciente al más antiguo."""
    sql = """
        SELECT m.id, m.producto_id, p.nombre AS producto_nombre, p.codigo AS producto_codigo,
               m.tipo, m.motivo, m.cantidad, m.stock_anterior, m.stock_nuevo,
               m.referencia_tipo, m.referencia_id,
               CASE m.referencia_tipo
                   WHEN 'venta'  THEN (SELECT numero FROM ventas  WHERE id = m.referencia_id)
                   WHEN 'compra' THEN (SELECT numero FROM compras WHERE id = m.referencia_id)
               END AS referencia_numero,
               m.notas, m.creado_en, u.nombre AS usuario
        FROM movimientos_inventario m
        JOIN productos p ON p.id = m.producto_id
        LEFT JOIN usuarios u ON u.id = m.usuario_id
        WHERE 1=1
    """
    params: list = []
    if producto_id:
        sql += " AND m.producto_id = %s"
        params.append(producto_id)
    if tipo:
        sql += " AND m.tipo = %s"
        params.append(tipo)
    if motivo:
        sql += " AND m.motivo = %s"
        params.append(motivo)
    sql += " ORDER BY m.creado_en DESC, m.id DESC LIMIT %s OFFSET %s"
    params += [limit, offset]
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())
