"""Acceso a datos de clientes, su vínculo con ventas y sus pagos (RF-07).

Trasladado desde clientes_modelo.py (DDL) y del SQL de clientes_consulta.py,
clientes_registro.py, clientes_actualizacion.py, clientes_eliminacion.py,
clientes_saldo.py y clientes_ventas.py.

Tablas (NO modifica `ventas`: el vínculo vive en una tabla aparte):
  clientes        → datos de contacto (nombre, documento, teléfono, email…)
  ventas_clientes → asocia una venta a un cliente + condición (contado/crédito)
  pagos_clientes  → pagos/abonos aplicados a ventas a crédito
Relaciones:
  clientes.creado_por        → usuarios(id)
  ventas_clientes.venta_id   → ventas(id) ON DELETE CASCADE  (PK: 1 cliente por venta)
  ventas_clientes.cliente_id → clientes(id)
  pagos_clientes.cliente_id / venta_id / usuario_id → clientes / ventas / usuarios
Saldo pendiente (calculado, no almacenado, para evitar inconsistencias):
  Σ (ventas.total − Σ pagos) de las ventas ACTIVAS a crédito del cliente.
"""
from src.repository.base_repository import fila_a_dict, filas_a_lista, nueva_conexion
from src.schemas.cliente_schema import CAMPOS_CLIENTE

# Subconsulta reutilizable: total pagado por venta (alias v = ventas)
SQL_PAGADO_VENTA = "(SELECT COALESCE(SUM(pc.monto), 0) FROM pagos_clientes pc WHERE pc.venta_id = v.id)"

# Saldo pendiente total de un cliente — usable como subconsulta ({cliente} = expresión del id)
SQL_SALDO_CLIENTE = f"""
    (SELECT COALESCE(SUM(v.total - {SQL_PAGADO_VENTA}), 0)
     FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
     WHERE vc.cliente_id = {{cliente}} AND vc.condicion_pago = 'credito' AND v.estado = 'activa')
"""

_SELECT_CLIENTE = f"""
    SELECT c.id, c.nombre, c.tipo_documento, c.numero_documento, c.telefono,
           c.email, c.direccion, c.notas, c.activo, c.creado_en, c.actualizado_en,
           {SQL_SALDO_CLIENTE.format(cliente="c.id")} AS saldo_pendiente,
           (SELECT COUNT(*) FROM ventas_clientes vc2 JOIN ventas v2 ON v2.id = vc2.venta_id
             WHERE vc2.cliente_id = c.id AND v2.estado = 'activa') AS compras
    FROM clientes c
"""


# ---- esquema ------------------------------------------------------------

def init_clientes() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS clientes (
            id               SERIAL PRIMARY KEY,
            nombre           TEXT NOT NULL,
            tipo_documento   TEXT NOT NULL DEFAULT 'NINGUNO'
                                 CHECK (tipo_documento IN ('NINGUNO','DNI','RUC','CE','PASAPORTE')),
            numero_documento TEXT NOT NULL DEFAULT '',
            telefono         TEXT NOT NULL DEFAULT '',
            email            TEXT NOT NULL DEFAULT '',
            direccion        TEXT NOT NULL DEFAULT '',
            notas            TEXT NOT NULL DEFAULT '',
            activo           BOOLEAN NOT NULL DEFAULT TRUE,
            creado_por       INTEGER REFERENCES usuarios(id),
            creado_en        TIMESTAMPTZ DEFAULT NOW(),
            actualizado_en   TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    # Documento único sólo cuando se informa (permite varios clientes sin documento)
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uq_clientes_documento
        ON clientes (tipo_documento, numero_documento)
        WHERE numero_documento <> ''
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS ventas_clientes (
            venta_id       INTEGER PRIMARY KEY REFERENCES ventas(id) ON DELETE CASCADE,
            cliente_id     INTEGER NOT NULL REFERENCES clientes(id),
            condicion_pago TEXT NOT NULL DEFAULT 'contado'
                               CHECK (condicion_pago IN ('contado', 'credito')),
            creado_en      TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_ventas_clientes_cliente
        ON ventas_clientes (cliente_id)
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pagos_clientes (
            id          SERIAL PRIMARY KEY,
            cliente_id  INTEGER NOT NULL REFERENCES clientes(id),
            venta_id    INTEGER NOT NULL REFERENCES ventas(id),
            monto       NUMERIC(10,2) NOT NULL CHECK (monto > 0),
            metodo_pago TEXT NOT NULL,
            tipo        TEXT NOT NULL DEFAULT 'abono' CHECK (tipo IN ('inicial', 'abono')),
            usuario_id  INTEGER REFERENCES usuarios(id),
            notas       TEXT NOT NULL DEFAULT '',
            fecha       TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_pagos_clientes_venta
        ON pagos_clientes (venta_id)
    """)
    cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_pagos_clientes_cliente
        ON pagos_clientes (cliente_id, fecha DESC)
    """)

    conn.close()


# ---- clientes: lectura --------------------------------------------------

def listar(cur, buscar: str | None, incluir_inactivos: bool, solo_con_saldo: bool) -> list[dict]:
    sql = f"SELECT * FROM ({_SELECT_CLIENTE}) t WHERE 1=1"
    params: list = []
    if not incluir_inactivos:
        sql += " AND t.activo = TRUE"
    if buscar:
        patron = f"%{buscar}%"
        sql += (" AND (t.nombre ILIKE %s OR t.numero_documento ILIKE %s"
                " OR t.telefono ILIKE %s OR t.email ILIKE %s)")
        params += [patron] * 4
    if solo_con_saldo:
        sql += " AND t.saldo_pendiente > 0"
    sql += " ORDER BY t.activo DESC, t.nombre"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def obtener(cur, cliente_id: int) -> dict | None:
    cur.execute(_SELECT_CLIENTE + " WHERE c.id = %s", (cliente_id,))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def historial_compras(cur, cliente_id: int, limit: int, offset: int) -> list[dict]:
    """Ventas del cliente (activas y anuladas) con pagado y saldo de cada una."""
    cur.execute(
        f"""SELECT v.id, v.numero, v.fecha, v.estado, v.total, v.metodo_pago,
                   vc.condicion_pago,
                   CASE WHEN vc.condicion_pago = 'contado' THEN v.total
                        ELSE {SQL_PAGADO_VENTA} END AS pagado,
                   CASE WHEN vc.condicion_pago = 'credito' AND v.estado = 'activa'
                        THEN v.total - {SQL_PAGADO_VENTA} ELSE 0 END AS saldo,
                   (SELECT COALESCE(SUM(dv.cantidad), 0) FROM detalle_ventas dv
                     WHERE dv.venta_id = v.id) AS unidades,
                   u.nombre AS cajero
            FROM ventas_clientes vc
            JOIN ventas v ON v.id = vc.venta_id
            JOIN usuarios u ON u.id = v.usuario_id
            WHERE vc.cliente_id = %s
            ORDER BY v.fecha DESC, v.id DESC
            LIMIT %s OFFSET %s""",
        (cliente_id, limit, offset),
    )
    return filas_a_lista(cur.fetchall())


def resumen_historial(cur, cliente_id: int) -> dict:
    cur.execute(
        """SELECT COUNT(*) AS compras, COALESCE(SUM(v.total), 0) AS total_comprado,
                  MAX(v.fecha) AS ultima_compra
           FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
           WHERE vc.cliente_id = %s AND v.estado = 'activa'""",
        (cliente_id,),
    )
    return fila_a_dict(cur.fetchone())


# ---- clientes: escritura ------------------------------------------------

def insertar(cur, usuario_id: int, datos: dict) -> int:
    """Lanza ErrorDuplicado si el documento ya existe."""
    cur.execute(
        """INSERT INTO clientes (nombre, tipo_documento, numero_documento, telefono,
                                 email, direccion, notas, creado_por)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (datos["nombre"], datos["tipo_documento"], datos["numero_documento"],
         datos["telefono"], datos["email"], datos["direccion"], datos["notas"], usuario_id),
    )
    return cur.fetchone()["id"]


def bloquear_para_edicion(cur, cliente_id: int):
    """Fila con 'activo' y los campos editables, bloqueada (FOR UPDATE)."""
    cur.execute(
        f"SELECT activo, {', '.join(CAMPOS_CLIENTE)} FROM clientes WHERE id = %s FOR UPDATE",
        (cliente_id,),
    )
    return cur.fetchone()


def actualizar(cur, cliente_id: int, datos: dict) -> None:
    """Lanza ErrorDuplicado si el documento ya existe en otro cliente."""
    asignaciones = ", ".join(f"{c} = %s" for c in CAMPOS_CLIENTE)
    cur.execute(
        f"UPDATE clientes SET {asignaciones}, actualizado_en = NOW() WHERE id = %s",
        [datos[c] for c in CAMPOS_CLIENTE] + [cliente_id],
    )


def bloquear_estado(cur, cliente_id: int):
    """(nombre, activo) del cliente bloqueado con FOR UPDATE, o None."""
    cur.execute("SELECT nombre, activo FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
    return cur.fetchone()


def bloquear_id(cur, cliente_id: int) -> bool:
    cur.execute("SELECT id FROM clientes WHERE id = %s FOR UPDATE", (cliente_id,))
    return cur.fetchone() is not None


def dar_de_baja(cur, cliente_id: int) -> None:
    cur.execute(
        "UPDATE clientes SET activo = FALSE, actualizado_en = NOW() WHERE id = %s",
        (cliente_id,),
    )


def reactivar(cur, cliente_id: int):
    cur.execute(
        "UPDATE clientes SET activo = TRUE, actualizado_en = NOW() WHERE id = %s RETURNING nombre",
        (cliente_id,),
    )
    return cur.fetchone()


# ---- saldo y pagos ------------------------------------------------------

def ventas_pendientes(cur, cliente_id: int) -> list:
    """Ventas activas a crédito con saldo > 0, de la más antigua a la más reciente."""
    cur.execute(
        f"""SELECT * FROM (
                SELECT v.id AS venta_id, v.numero, v.fecha, v.total,
                       {SQL_PAGADO_VENTA} AS pagado,
                       v.total - {SQL_PAGADO_VENTA} AS saldo
                FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
                WHERE vc.cliente_id = %s AND vc.condicion_pago = 'credito'
                  AND v.estado = 'activa'
            ) t WHERE t.saldo > 0
            ORDER BY t.fecha, t.venta_id""",
        (cliente_id,),
    )
    return cur.fetchall()


def total_por_cobrar(cur) -> float:
    """Suma del saldo pendiente de todos los clientes."""
    cur.execute(f"""
        SELECT COALESCE(SUM(v.total - {SQL_PAGADO_VENTA}), 0) AS total
        FROM ventas_clientes vc JOIN ventas v ON v.id = vc.venta_id
        WHERE vc.condicion_pago = 'credito' AND v.estado = 'activa'
    """)
    return float(cur.fetchone()["total"])


def insertar_pago(cur, cliente_id: int, venta_id: int, monto, metodo_pago: str,
                  tipo: str, usuario_id: int, notas: str = "") -> int:
    cur.execute(
        """INSERT INTO pagos_clientes (cliente_id, venta_id, monto, metodo_pago, tipo, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (cliente_id, venta_id, monto, metodo_pago, tipo, usuario_id, notas),
    )
    return cur.fetchone()["id"]


def listar_pagos(cur, cliente_id: int, limit: int = 100) -> list[dict]:
    cur.execute(
        """SELECT pc.id, pc.venta_id, v.numero AS venta_numero, v.estado AS venta_estado,
                  pc.monto, pc.metodo_pago, pc.tipo, pc.notas, pc.fecha, u.nombre AS usuario
           FROM pagos_clientes pc
           JOIN ventas v ON v.id = pc.venta_id
           LEFT JOIN usuarios u ON u.id = pc.usuario_id
           WHERE pc.cliente_id = %s
           ORDER BY pc.fecha DESC, pc.id DESC LIMIT %s""",
        (cliente_id, limit),
    )
    return filas_a_lista(cur.fetchall())


# ---- vínculo venta ↔ cliente --------------------------------------------

def vincular_venta(cur, venta_id: int, cliente_id: int, condicion: str) -> None:
    cur.execute(
        "INSERT INTO ventas_clientes (venta_id, cliente_id, condicion_pago) VALUES (%s, %s, %s)",
        (venta_id, cliente_id, condicion),
    )


def cliente_de_venta(cur, venta_id: int):
    """Cliente, condición y total pagado de una venta, o None si era anónima."""
    cur.execute(
        """SELECT vc.cliente_id, vc.condicion_pago, c.nombre AS cliente_nombre,
                  (SELECT COALESCE(SUM(monto), 0) FROM pagos_clientes WHERE venta_id = %s) AS pagado
           FROM ventas_clientes vc JOIN clientes c ON c.id = vc.cliente_id
           WHERE vc.venta_id = %s""",
        (venta_id, venta_id),
    )
    return cur.fetchone()
