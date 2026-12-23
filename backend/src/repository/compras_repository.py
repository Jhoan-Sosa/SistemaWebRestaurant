"""Acceso a datos de compras, órdenes de compra y recepciones.

Trasladado desde compras_modelo.py (DDL) y del SQL de compras_consulta.py,
compras_actualizacion_inventario.py, compras_orden.py, compras_recepcion.py y
proveedores_compras.py (vínculo compra ↔ proveedor).

Ciclo: orden de compra → recepción(es) de mercancía → entrada de inventario.
Cada recepción se registra como una fila de `compras` con su `detalle_compras`;
así la entrada de stock reutiliza el mismo camino que las compras directas.

Tablas (todas aditivas; compras y detalle_compras ya existían y NO se alteran):
  compras                → documento de ingreso de mercadería
  detalle_compras        → ítems ingresados (producto, cantidad, costo)
  ordenes_compra         → cabecera de la orden (proveedor, estado, condición de pago)
  detalle_ordenes_compra → ítems pedidos y cantidad ya recibida
  recepciones_compra     → vínculo 1:1 de una compra con su proveedor/orden y su
                           condición de pago (contado/crédito → cuentas por pagar)
Relaciones:
  compras.usuario_id → usuarios(id); detalle_compras.compra_id → compras(id) ON DELETE CASCADE
  ordenes_compra.proveedor_id / usuario_id / cancelada_por → proveedores / usuarios
  detalle_ordenes_compra.orden_id → ordenes_compra(id) ON DELETE CASCADE
  recepciones_compra.compra_id (PK) → compras(id) ON DELETE CASCADE
  recepciones_compra.orden_id → ordenes_compra(id) (NULL = compra directa)
  recepciones_compra.proveedor_id → proveedores(id) (NULL = sin proveedor registrado)
Compras antiguas sin fila en recepciones_compra = al contado y pagadas.
"""
from src.repository.base_repository import fila_a_dict, filas_a_lista, nueva_conexion
from src.repository.finanzas_repository import SQL_PAGADO_COMPRA, SQL_SALDO_COMPRA

_SELECT_COMPRA = f"""
    SELECT c.id, c.numero, c.fecha, c.proveedor, c.total, c.notas,
           u.nombre AS usuario,
           (SELECT COUNT(*) FROM detalle_compras d WHERE d.compra_id = c.id) AS items,
           rc.proveedor_id, pr.razon_social AS proveedor_nombre,
           rc.orden_id, oc.numero AS orden_numero,
           COALESCE(rc.condicion_pago, 'contado') AS condicion_pago,
           rc.metodo_pago, rc.fecha_vencimiento,
           {SQL_PAGADO_COMPRA} AS pagado,
           COALESCE({SQL_SALDO_COMPRA}, 0) AS saldo
    FROM compras c
    JOIN usuarios u ON u.id = c.usuario_id
    LEFT JOIN recepciones_compra rc ON rc.compra_id = c.id
    LEFT JOIN proveedores pr ON pr.id = rc.proveedor_id
    LEFT JOIN ordenes_compra oc ON oc.id = rc.orden_id
"""

_SELECT_ORDEN = """
    SELECT oc.id, oc.numero, oc.fecha, oc.fecha_entrega, oc.estado, oc.condicion_pago,
           oc.total, oc.notas, oc.proveedor_id, pr.razon_social AS proveedor,
           u.nombre AS usuario, oc.cancelada_en, oc.motivo_cancelacion,
           (SELECT COALESCE(SUM(d.cantidad), 0) FROM detalle_ordenes_compra d WHERE d.orden_id = oc.id) AS unidades,
           (SELECT COALESCE(SUM(d.cantidad_recibida), 0) FROM detalle_ordenes_compra d WHERE d.orden_id = oc.id) AS unidades_recibidas
    FROM ordenes_compra oc
    JOIN proveedores pr ON pr.id = oc.proveedor_id
    JOIN usuarios u ON u.id = oc.usuario_id
"""


# ---- esquema ------------------------------------------------------------

def init_compras() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS compras (
            id         SERIAL PRIMARY KEY,
            numero     TEXT UNIQUE NOT NULL,
            usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
            proveedor  TEXT NOT NULL DEFAULT '',
            fecha      TIMESTAMPTZ DEFAULT NOW(),
            total      NUMERIC(10,2) NOT NULL DEFAULT 0,
            notas      TEXT DEFAULT ''
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS detalle_compras (
            id             SERIAL PRIMARY KEY,
            compra_id      INTEGER NOT NULL REFERENCES compras(id) ON DELETE CASCADE,
            producto_id    INTEGER NOT NULL REFERENCES productos(id),
            cantidad       INTEGER NOT NULL CHECK (cantidad > 0),
            costo_unitario NUMERIC(10,2) NOT NULL CHECK (costo_unitario >= 0),
            subtotal       NUMERIC(10,2) NOT NULL
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ordenes_compra (
            id                 SERIAL PRIMARY KEY,
            numero             TEXT UNIQUE NOT NULL,
            proveedor_id       INTEGER NOT NULL REFERENCES proveedores(id),
            usuario_id         INTEGER NOT NULL REFERENCES usuarios(id),
            fecha              TIMESTAMPTZ DEFAULT NOW(),
            fecha_entrega      DATE,
            estado             TEXT NOT NULL DEFAULT 'pendiente'
                                   CHECK (estado IN ('pendiente', 'parcial', 'recibida', 'cancelada')),
            condicion_pago     TEXT NOT NULL DEFAULT 'contado'
                                   CHECK (condicion_pago IN ('contado', 'credito')),
            total              NUMERIC(12,2) NOT NULL DEFAULT 0,
            notas              TEXT NOT NULL DEFAULT '',
            actualizado_en     TIMESTAMPTZ DEFAULT NOW(),
            cancelada_en       TIMESTAMPTZ,
            cancelada_por      INTEGER REFERENCES usuarios(id),
            motivo_cancelacion TEXT NOT NULL DEFAULT ''
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ordenes_compra_proveedor ON ordenes_compra (proveedor_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_ordenes_compra_estado ON ordenes_compra (estado)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS detalle_ordenes_compra (
            id                SERIAL PRIMARY KEY,
            orden_id          INTEGER NOT NULL REFERENCES ordenes_compra(id) ON DELETE CASCADE,
            producto_id       INTEGER NOT NULL REFERENCES productos(id),
            cantidad          INTEGER NOT NULL CHECK (cantidad > 0),
            cantidad_recibida INTEGER NOT NULL DEFAULT 0 CHECK (cantidad_recibida >= 0),
            costo_unitario    NUMERIC(10,2) NOT NULL CHECK (costo_unitario >= 0),
            subtotal          NUMERIC(12,2) NOT NULL,
            UNIQUE (orden_id, producto_id),
            CHECK (cantidad_recibida <= cantidad)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS recepciones_compra (
            compra_id         INTEGER PRIMARY KEY REFERENCES compras(id) ON DELETE CASCADE,
            orden_id          INTEGER REFERENCES ordenes_compra(id),
            proveedor_id      INTEGER REFERENCES proveedores(id),
            condicion_pago    TEXT NOT NULL DEFAULT 'contado'
                                  CHECK (condicion_pago IN ('contado', 'credito')),
            metodo_pago       TEXT,
            fecha_vencimiento DATE,
            creado_en         TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_recepciones_compra_orden ON recepciones_compra (orden_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_recepciones_compra_proveedor ON recepciones_compra (proveedor_id)")

    conn.close()


# ---- compras: lectura ---------------------------------------------------

def listar_compras(cur, limit: int, offset: int, proveedor_id: int | None,
                   orden_id: int | None) -> list[dict]:
    sql = _SELECT_COMPRA + " WHERE 1=1"
    params: list = []
    if proveedor_id:
        sql += " AND rc.proveedor_id = %s"
        params.append(proveedor_id)
    if orden_id:
        sql += " AND rc.orden_id = %s"
        params.append(orden_id)
    sql += " ORDER BY c.fecha DESC, c.id DESC LIMIT %s OFFSET %s"
    cur.execute(sql, params + [limit, offset])
    return filas_a_lista(cur.fetchall())


def obtener_compra(cur, compra_id: int) -> dict | None:
    cur.execute(_SELECT_COMPRA + " WHERE c.id = %s", (compra_id,))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def detalle_compra(cur, compra_id: int) -> list[dict]:
    cur.execute(
        """SELECT d.*, p.nombre AS producto_nombre, p.codigo AS producto_codigo
           FROM detalle_compras d JOIN productos p ON p.id = d.producto_id
           WHERE d.compra_id = %s ORDER BY d.id""",
        (compra_id,),
    )
    return filas_a_lista(cur.fetchall())


# ---- compras: escritura -------------------------------------------------

def insertar_compra(cur, numero: str, usuario_id: int, proveedor: str, total, notas: str) -> int:
    cur.execute(
        """INSERT INTO compras (numero, usuario_id, proveedor, total, notas)
           VALUES (%s, %s, %s, %s, %s) RETURNING id""",
        (numero, usuario_id, proveedor, total, notas),
    )
    return cur.fetchone()["id"]


def insertar_detalle_compra(cur, compra_id: int, item: dict, subtotal) -> None:
    cur.execute(
        """INSERT INTO detalle_compras (compra_id, producto_id, cantidad, costo_unitario, subtotal)
           VALUES (%s, %s, %s, %s, %s)""",
        (compra_id, item["producto_id"], item["cantidad"], item["costo_unitario"], subtotal),
    )


def insertar_recepcion(cur, compra_id: int, orden_id: int | None, proveedor_id: int | None,
                       condicion_pago: str, metodo_pago: str | None, fecha_vencimiento) -> None:
    cur.execute(
        """INSERT INTO recepciones_compra
               (compra_id, orden_id, proveedor_id, condicion_pago, metodo_pago, fecha_vencimiento)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (compra_id, orden_id, proveedor_id, condicion_pago, metodo_pago, fecha_vencimiento),
    )


# ---- órdenes: lectura ---------------------------------------------------

def listar_ordenes(cur, estado: str | None, proveedor_id: int | None,
                   limit: int, offset: int) -> list[dict]:
    sql = _SELECT_ORDEN + " WHERE 1=1"
    params: list = []
    if estado == "abiertas":
        sql += " AND oc.estado IN ('pendiente', 'parcial')"
    elif estado:
        sql += " AND oc.estado = %s"
        params.append(estado)
    if proveedor_id:
        sql += " AND oc.proveedor_id = %s"
        params.append(proveedor_id)
    sql += " ORDER BY oc.fecha DESC, oc.id DESC LIMIT %s OFFSET %s"
    cur.execute(sql, params + [limit, offset])
    return filas_a_lista(cur.fetchall())


def obtener_orden(cur, orden_id: int) -> dict | None:
    cur.execute(_SELECT_ORDEN + " WHERE oc.id = %s", (orden_id,))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def detalle_orden(cur, orden_id: int) -> list[dict]:
    cur.execute(
        """SELECT d.id, d.producto_id, p.codigo AS producto_codigo, p.nombre AS producto_nombre,
                  p.activo AS producto_activo, d.cantidad, d.cantidad_recibida,
                  d.cantidad - d.cantidad_recibida AS pendiente, d.costo_unitario, d.subtotal
           FROM detalle_ordenes_compra d JOIN productos p ON p.id = d.producto_id
           WHERE d.orden_id = %s ORDER BY d.id""",
        (orden_id,),
    )
    return filas_a_lista(cur.fetchall())


def pedido_de_orden(cur, orden_id: int) -> list:
    """Líneas pedidas (con lo ya recibido y el nombre del producto) para una recepción."""
    cur.execute(
        """SELECT d.id, d.producto_id, d.cantidad, d.cantidad_recibida, d.costo_unitario,
                  p.nombre
           FROM detalle_ordenes_compra d JOIN productos p ON p.id = d.producto_id
           WHERE d.orden_id = %s""",
        (orden_id,),
    )
    return cur.fetchall()


def bloquear_orden(cur, orden_id: int):
    cur.execute("SELECT * FROM ordenes_compra WHERE id = %s FOR UPDATE", (orden_id,))
    return cur.fetchone()


def orden_completa(cur, orden_id: int) -> bool:
    cur.execute(
        """SELECT BOOL_AND(cantidad_recibida = cantidad) AS completa
           FROM detalle_ordenes_compra WHERE orden_id = %s""",
        (orden_id,),
    )
    return cur.fetchone()["completa"]


# ---- órdenes: escritura -------------------------------------------------

def insertar_orden(cur, numero: str, usuario_id: int, datos: dict) -> int:
    cur.execute(
        """INSERT INTO ordenes_compra (numero, proveedor_id, usuario_id, fecha_entrega,
                                       condicion_pago, notas)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (numero, datos["proveedor_id"], usuario_id, datos["fecha_entrega"],
         datos["condicion_pago"], datos["notas"]),
    )
    return cur.fetchone()["id"]


def insertar_detalle_orden(cur, orden_id: int, item: dict, subtotal) -> None:
    cur.execute(
        """INSERT INTO detalle_ordenes_compra (orden_id, producto_id, cantidad, costo_unitario, subtotal)
           VALUES (%s, %s, %s, %s, %s)""",
        (orden_id, item["producto_id"], item["cantidad"], item["costo_unitario"], subtotal),
    )


def borrar_detalle_orden(cur, orden_id: int) -> None:
    cur.execute("DELETE FROM detalle_ordenes_compra WHERE orden_id = %s", (orden_id,))


def fijar_total_orden(cur, orden_id: int, total) -> None:
    cur.execute("UPDATE ordenes_compra SET total = %s WHERE id = %s", (total, orden_id))


def actualizar_orden(cur, orden_id: int, datos: dict, total) -> None:
    cur.execute(
        """UPDATE ordenes_compra SET proveedor_id = %s, fecha_entrega = %s, condicion_pago = %s,
                  notas = %s, total = %s, actualizado_en = NOW()
           WHERE id = %s""",
        (datos["proveedor_id"], datos["fecha_entrega"], datos["condicion_pago"],
         datos["notas"], total, orden_id),
    )


def cancelar_orden(cur, orden_id: int, usuario_id: int, motivo: str) -> None:
    cur.execute(
        """UPDATE ordenes_compra SET estado = 'cancelada', cancelada_en = NOW(),
                  cancelada_por = %s, motivo_cancelacion = %s, actualizado_en = NOW()
           WHERE id = %s""",
        (usuario_id, motivo, orden_id),
    )


def sumar_recibido(cur, orden_id: int, producto_id: int, cantidad: int) -> None:
    cur.execute(
        """UPDATE detalle_ordenes_compra SET cantidad_recibida = cantidad_recibida + %s
           WHERE orden_id = %s AND producto_id = %s""",
        (cantidad, orden_id, producto_id),
    )


def fijar_estado_orden(cur, orden_id: int, estado: str) -> None:
    cur.execute("UPDATE ordenes_compra SET estado = %s, actualizado_en = NOW() WHERE id = %s",
                (estado, orden_id))
