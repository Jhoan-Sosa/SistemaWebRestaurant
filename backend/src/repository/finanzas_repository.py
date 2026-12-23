"""Acceso a datos de finanzas (RF-09).

Trasladado desde finanzas_modelo.py (DDL) y del SQL de finanzas_movimientos.py,
finanzas_ingresos.py, finanzas_egresos.py, finanzas_balance.py,
finanzas_caja_diaria.py, finanzas_caja_bloqueo.py, finanzas_cuentas_cobrar.py
y finanzas_cuentas_pagar.py.

Tablas propias (los ingresos por ventas/cobros y los egresos por compras NO se
copian: se leen de sus tablas de origen, así finanzas nunca se desincroniza):
  pagos_proveedores       → pagos/abonos a compras a crédito (cuentas por pagar)
  movimientos_financieros → ingresos y egresos manuales, con anulación lógica
  cajas_diarias           → apertura y cierre de caja por día (arqueo de efectivo)
Relaciones:
  pagos_proveedores.compra_id / proveedor_id / usuario_id → compras / proveedores / usuarios
  movimientos_financieros.usuario_id / anulado_por        → usuarios(id)
  cajas_diarias.abierta_por / cerrada_por                 → usuarios(id)

Flujos: un "flujo" ('ingresos' o 'egresos') es un UNION ALL de varias fuentes
con las columnas fecha, momento, origen, referencia_id, referencia, concepto,
metodo_pago, monto. Usa los parámetros con nombre %(tz)s, %(desde)s, %(hasta)s.
  ingresos: ventas ACTIVAS al contado + cobros a clientes (ventas activas) + manuales.
  egresos:  compras al CONTADO (las antiguas sin condición = contado y efectivo)
            + pagos a proveedores + manuales.
"""
from src.repository.base_repository import fila_a_dict, filas_a_lista, nueva_conexion
from src.repository.clientes_repository import SQL_PAGADO_VENTA
from src.repository.fechas_repository import SQL_FECHA_LOCAL, parametros_periodo, zona

# ---- subconsultas de saldos de compras (las reutilizan compras y proveedores) ----

# Total pagado de una compra (alias c = compras)
SQL_PAGADO_COMPRA = "(SELECT COALESCE(SUM(pp.monto), 0) FROM pagos_proveedores pp WHERE pp.compra_id = c.id)"

# Saldo por pagar de un proveedor (placeholder {proveedor}) — usable como subconsulta
SQL_SALDO_PROVEEDOR = f"""
    (SELECT COALESCE(SUM(c.total - {SQL_PAGADO_COMPRA}), 0)
     FROM recepciones_compra rc JOIN compras c ON c.id = rc.compra_id
     WHERE rc.proveedor_id = {{proveedor}} AND rc.condicion_pago = 'credito')
"""

# Saldo de una compra (alias c = compras, rc = recepciones_compra LEFT JOIN)
SQL_SALDO_COMPRA = f"(CASE WHEN rc.condicion_pago = 'credito' THEN c.total - {SQL_PAGADO_COMPRA} ELSE 0 END)"

# ---- flujos -------------------------------------------------------------

_SQL_FUENTES_INGRESOS = f"""
    SELECT {SQL_FECHA_LOCAL('v.fecha')} AS fecha, v.fecha AS momento, 'venta' AS origen,
           v.id AS referencia_id, v.numero AS referencia,
           'Venta al contado' || COALESCE(' - ' || c.nombre, '') AS concepto,
           v.metodo_pago, v.total AS monto
    FROM ventas v
    LEFT JOIN ventas_clientes vc ON vc.venta_id = v.id
    LEFT JOIN clientes c ON c.id = vc.cliente_id
    WHERE v.estado = 'activa' AND COALESCE(vc.condicion_pago, 'contado') = 'contado'
    UNION ALL
    SELECT {SQL_FECHA_LOCAL('pc.fecha')}, pc.fecha, 'cobro_cliente', pc.id, v.numero,
           (CASE pc.tipo WHEN 'inicial' THEN 'Pago inicial de ' ELSE 'Abono de ' END) || c.nombre,
           pc.metodo_pago, pc.monto
    FROM pagos_clientes pc
    JOIN ventas v ON v.id = pc.venta_id
    JOIN clientes c ON c.id = pc.cliente_id
    WHERE v.estado = 'activa'
    UNION ALL
    SELECT mf.fecha, mf.creado_en, 'manual', mf.id, mf.categoria, mf.concepto,
           mf.metodo_pago, mf.monto
    FROM movimientos_financieros mf
    WHERE mf.tipo = 'ingreso' AND NOT mf.anulado
"""

_SQL_FUENTES_EGRESOS = f"""
    SELECT {SQL_FECHA_LOCAL('c.fecha')} AS fecha, c.fecha AS momento, 'compra' AS origen,
           c.id AS referencia_id, c.numero AS referencia,
           'Compra al contado' || CASE WHEN c.proveedor <> '' THEN ' - ' || c.proveedor ELSE '' END AS concepto,
           COALESCE(rc.metodo_pago, 'efectivo') AS metodo_pago, c.total AS monto
    FROM compras c
    LEFT JOIN recepciones_compra rc ON rc.compra_id = c.id
    WHERE COALESCE(rc.condicion_pago, 'contado') = 'contado'
    UNION ALL
    SELECT {SQL_FECHA_LOCAL('pp.fecha')}, pp.fecha, 'pago_proveedor', pp.id, c.numero,
           'Pago a ' || COALESCE(pr.razon_social, NULLIF(c.proveedor, ''), 'proveedor'),
           pp.metodo_pago, pp.monto
    FROM pagos_proveedores pp
    JOIN compras c ON c.id = pp.compra_id
    LEFT JOIN proveedores pr ON pr.id = pp.proveedor_id
    UNION ALL
    SELECT mf.fecha, mf.creado_en, 'manual', mf.id, mf.categoria, mf.concepto,
           mf.metodo_pago, mf.monto
    FROM movimientos_financieros mf
    WHERE mf.tipo = 'egreso' AND NOT mf.anulado
"""

_FUENTES = {"ingresos": _SQL_FUENTES_INGRESOS, "egresos": _SQL_FUENTES_EGRESOS}
_AGRUPABLES = ("origen", "metodo_pago", "fecha")


# ---- esquema ------------------------------------------------------------

def init_finanzas() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS pagos_proveedores (
            id           SERIAL PRIMARY KEY,
            compra_id    INTEGER NOT NULL REFERENCES compras(id),
            proveedor_id INTEGER REFERENCES proveedores(id),
            monto        NUMERIC(12,2) NOT NULL CHECK (monto > 0),
            metodo_pago  TEXT NOT NULL,
            usuario_id   INTEGER REFERENCES usuarios(id),
            notas        TEXT NOT NULL DEFAULT '',
            fecha        TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pagos_proveedores_compra ON pagos_proveedores (compra_id)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_pagos_proveedores_proveedor ON pagos_proveedores (proveedor_id)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS movimientos_financieros (
            id               SERIAL PRIMARY KEY,
            tipo             TEXT NOT NULL CHECK (tipo IN ('ingreso', 'egreso')),
            categoria        TEXT NOT NULL,
            concepto         TEXT NOT NULL,
            monto            NUMERIC(12,2) NOT NULL CHECK (monto > 0),
            metodo_pago      TEXT NOT NULL,
            fecha            DATE NOT NULL,
            usuario_id       INTEGER REFERENCES usuarios(id),
            notas            TEXT NOT NULL DEFAULT '',
            anulado          BOOLEAN NOT NULL DEFAULT FALSE,
            anulado_en       TIMESTAMPTZ,
            anulado_por      INTEGER REFERENCES usuarios(id),
            motivo_anulacion TEXT NOT NULL DEFAULT '',
            creado_en        TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_movimientos_financieros_fecha ON movimientos_financieros (fecha)")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS cajas_diarias (
            id             SERIAL PRIMARY KEY,
            fecha          DATE UNIQUE NOT NULL,
            monto_apertura NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (monto_apertura >= 0),
            estado         TEXT NOT NULL DEFAULT 'abierta' CHECK (estado IN ('abierta', 'cerrada')),
            abierta_por    INTEGER REFERENCES usuarios(id),
            abierta_en     TIMESTAMPTZ DEFAULT NOW(),
            notas_apertura TEXT NOT NULL DEFAULT '',
            monto_esperado NUMERIC(12,2),
            monto_contado  NUMERIC(12,2),
            diferencia     NUMERIC(12,2),
            cerrada_por    INTEGER REFERENCES usuarios(id),
            cerrada_en     TIMESTAMPTZ,
            notas_cierre   TEXT NOT NULL DEFAULT ''
        )
    """)

    conn.close()


# ---- flujos: consulta y agrupación --------------------------------------

def consultar_flujo(cur, flujo: str, desde, hasta, metodo: str | None = None,
                    limit: int | None = None) -> list[dict]:
    params = parametros_periodo(desde, hasta)
    sql = f"SELECT * FROM ({_FUENTES[flujo]}) f WHERE f.fecha BETWEEN %(desde)s AND %(hasta)s"
    if metodo:
        sql += " AND f.metodo_pago = %(metodo)s"
        params["metodo"] = metodo
    sql += " ORDER BY f.momento DESC, f.referencia_id DESC"
    if limit:
        sql += " LIMIT %(limit)s"
        params["limit"] = limit
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def agrupar_flujo(cur, flujo: str, desde, hasta, campo: str,
                  metodo: str | None = None) -> list[dict]:
    if campo not in _AGRUPABLES:
        raise ValueError(f"No se puede agrupar por '{campo}'.")
    params = parametros_periodo(desde, hasta)
    filtro = ""
    if metodo:
        filtro = " AND f.metodo_pago = %(metodo)s"
        params["metodo"] = metodo
    cur.execute(
        f"""SELECT f.{campo} AS clave, COUNT(*) AS cantidad, COALESCE(SUM(f.monto), 0) AS total
            FROM ({_FUENTES[flujo]}) f
            WHERE f.fecha BETWEEN %(desde)s AND %(hasta)s{filtro}
            GROUP BY f.{campo} ORDER BY {'f.fecha' if campo == 'fecha' else 'total DESC'}""",
        params,
    )
    return filas_a_lista(cur.fetchall())


def serie_diaria(cur, desde, hasta) -> list[dict]:
    """Ingresos, egresos y neto por día del período."""
    cur.execute(
        f"""SELECT d::date AS fecha,
                   COALESCE(i.total, 0) AS ingresos,
                   COALESCE(e.total, 0) AS egresos,
                   COALESCE(i.total, 0) - COALESCE(e.total, 0) AS neto
            FROM generate_series(%(desde)s::date, %(hasta)s::date, INTERVAL '1 day') d
            LEFT JOIN (SELECT fecha, SUM(monto) AS total FROM ({_SQL_FUENTES_INGRESOS}) x
                       GROUP BY fecha) i ON i.fecha = d::date
            LEFT JOIN (SELECT fecha, SUM(monto) AS total FROM ({_SQL_FUENTES_EGRESOS}) y
                       GROUP BY fecha) e ON e.fecha = d::date
            ORDER BY 1""",
        parametros_periodo(desde, hasta),
    )
    return filas_a_lista(cur.fetchall())


def devengado(cur, desde, hasta) -> tuple:
    """(ventas activas, compras) del período: filas con cantidad y total."""
    params = parametros_periodo(desde, hasta)
    cur.execute(
        f"""SELECT COUNT(*) AS cantidad, COALESCE(SUM(total), 0) AS total FROM ventas
            WHERE estado = 'activa' AND {SQL_FECHA_LOCAL('fecha')} BETWEEN %(desde)s AND %(hasta)s""",
        params,
    )
    ventas = cur.fetchone()
    cur.execute(
        f"""SELECT COUNT(*) AS cantidad, COALESCE(SUM(total), 0) AS total FROM compras
            WHERE {SQL_FECHA_LOCAL('fecha')} BETWEEN %(desde)s AND %(hasta)s""",
        params,
    )
    return ventas, cur.fetchone()


# ---- movimientos manuales -----------------------------------------------

def insertar_movimiento(cur, tipo: str, datos: dict, fecha, usuario_id: int) -> dict:
    cur.execute(
        """INSERT INTO movimientos_financieros
               (tipo, categoria, concepto, monto, metodo_pago, fecha, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING *""",
        (tipo, datos["categoria"], datos["concepto"], datos["monto"], datos["metodo_pago"],
         fecha, usuario_id, datos.get("notas", "")),
    )
    return fila_a_dict(cur.fetchone())


def bloquear_movimiento(cur, movimiento_id: int):
    cur.execute("SELECT * FROM movimientos_financieros WHERE id = %s FOR UPDATE", (movimiento_id,))
    return cur.fetchone()


def marcar_movimiento_anulado(cur, movimiento_id: int, usuario_id: int, motivo: str) -> None:
    cur.execute(
        """UPDATE movimientos_financieros
           SET anulado = TRUE, anulado_en = NOW(), anulado_por = %s, motivo_anulacion = %s
           WHERE id = %s""",
        (usuario_id, motivo, movimiento_id),
    )


# ---- caja diaria --------------------------------------------------------

def estado_caja_compartido(cur, fecha):
    """Estado de la caja del día con bloqueo compartido (FOR SHARE); None si no existe.
    Cerrar la caja requiere FOR UPDATE: un cierre y un movimiento se serializan."""
    cur.execute("SELECT estado FROM cajas_diarias WHERE fecha = %s FOR SHARE", (fecha,))
    return cur.fetchone()


def caja_con_usuarios(cur, fecha):
    cur.execute(
        """SELECT cd.*, ua.nombre AS abierta_por_nombre, uc.nombre AS cerrada_por_nombre
           FROM cajas_diarias cd
           LEFT JOIN usuarios ua ON ua.id = cd.abierta_por
           LEFT JOIN usuarios uc ON uc.id = cd.cerrada_por
           WHERE cd.fecha = %s""",
        (fecha,),
    )
    return cur.fetchone()


def insertar_caja(cur, fecha, monto_apertura, usuario_id: int, notas: str) -> int:
    """Lanza ErrorDuplicado si la caja del día ya existe."""
    cur.execute(
        """INSERT INTO cajas_diarias (fecha, monto_apertura, abierta_por, notas_apertura)
           VALUES (%s, %s, %s, %s) RETURNING id""",
        (fecha, monto_apertura, usuario_id, notas),
    )
    return cur.fetchone()["id"]


def bloquear_caja(cur, fecha):
    cur.execute("SELECT * FROM cajas_diarias WHERE fecha = %s FOR UPDATE", (fecha,))
    return cur.fetchone()


def cerrar_caja(cur, caja_id: int, esperado, contado, diferencia, usuario_id: int, notas: str) -> None:
    cur.execute(
        """UPDATE cajas_diarias
           SET estado = 'cerrada', monto_esperado = %s, monto_contado = %s, diferencia = %s,
               cerrada_por = %s, cerrada_en = NOW(), notas_cierre = %s
           WHERE id = %s""",
        (esperado, contado, diferencia, usuario_id, notas, caja_id),
    )


def listar_cajas(cur, limit: int) -> list[dict]:
    cur.execute(
        """SELECT cd.id, cd.fecha, cd.estado, cd.monto_apertura, cd.monto_esperado,
                  cd.monto_contado, cd.diferencia, cd.abierta_en, cd.cerrada_en,
                  ua.nombre AS abierta_por, uc.nombre AS cerrada_por
           FROM cajas_diarias cd
           LEFT JOIN usuarios ua ON ua.id = cd.abierta_por
           LEFT JOIN usuarios uc ON uc.id = cd.cerrada_por
           ORDER BY cd.fecha DESC LIMIT %s""",
        (limit,),
    )
    return filas_a_lista(cur.fetchall())


# ---- cuentas por cobrar -------------------------------------------------

def cuentas_cobrar(cur, cliente_id: int | None) -> list:
    """Ventas activas a crédito con saldo > 0 (fecha = día local), de la más antigua."""
    cur.execute(
        f"""SELECT * FROM (
                SELECT v.id AS venta_id, v.numero, {SQL_FECHA_LOCAL('v.fecha')} AS fecha, v.total,
                       vc.cliente_id, c.nombre AS cliente, c.telefono,
                       {SQL_PAGADO_VENTA} AS pagado,
                       v.total - {SQL_PAGADO_VENTA} AS saldo
                FROM ventas_clientes vc
                JOIN ventas v ON v.id = vc.venta_id
                JOIN clientes c ON c.id = vc.cliente_id
                WHERE vc.condicion_pago = 'credito' AND v.estado = 'activa'
                  AND (%(cliente)s::int IS NULL OR vc.cliente_id = %(cliente)s::int)
            ) t WHERE t.saldo > 0
            ORDER BY t.fecha, t.venta_id""",
        {"tz": zona(), "cliente": cliente_id},
    )
    return cur.fetchall()


# ---- cuentas por pagar y pagos a proveedores ----------------------------

def saldo_proveedor(cur, proveedor_id: int):
    cur.execute(f"SELECT {SQL_SALDO_PROVEEDOR.format(proveedor='%s')} AS saldo", (proveedor_id,))
    return cur.fetchone()["saldo"]


def total_por_pagar(cur) -> float:
    cur.execute(f"""
        SELECT COALESCE(SUM(c.total - {SQL_PAGADO_COMPRA}), 0) AS total
        FROM recepciones_compra rc JOIN compras c ON c.id = rc.compra_id
        WHERE rc.condicion_pago = 'credito'
    """)
    return float(cur.fetchone()["total"])


def cuentas_pagar(cur, proveedor_id: int | None) -> list:
    cur.execute(
        f"""SELECT * FROM (
                SELECT c.id AS compra_id, c.numero, c.fecha, c.total,
                       rc.proveedor_id, COALESCE(pr.razon_social, c.proveedor) AS proveedor,
                       oc.numero AS orden_numero, rc.fecha_vencimiento,
                       {SQL_PAGADO_COMPRA} AS pagado,
                       c.total - {SQL_PAGADO_COMPRA} AS saldo
                FROM recepciones_compra rc
                JOIN compras c ON c.id = rc.compra_id
                LEFT JOIN proveedores pr ON pr.id = rc.proveedor_id
                LEFT JOIN ordenes_compra oc ON oc.id = rc.orden_id
                WHERE rc.condicion_pago = 'credito'
                  AND (%(proveedor)s::int IS NULL OR rc.proveedor_id = %(proveedor)s::int)
            ) t WHERE t.saldo > 0
            ORDER BY t.fecha_vencimiento NULLS LAST, t.compra_id""",
        {"proveedor": proveedor_id},
    )
    return cur.fetchall()


def bloquear_compra_para_pago(cur, compra_id: int):
    cur.execute(
        """SELECT c.id, c.numero, c.total, rc.condicion_pago, rc.proveedor_id
           FROM compras c LEFT JOIN recepciones_compra rc ON rc.compra_id = c.id
           WHERE c.id = %s FOR UPDATE OF c""",
        (compra_id,),
    )
    return cur.fetchone()


def pagado_compra(cur, compra_id: int):
    cur.execute(f"SELECT {SQL_PAGADO_COMPRA} AS pagado FROM compras c WHERE c.id = %s", (compra_id,))
    return cur.fetchone()["pagado"]


def insertar_pago_proveedor(cur, compra_id: int, proveedor_id, monto, metodo_pago: str,
                            usuario_id: int, notas: str) -> int:
    cur.execute(
        """INSERT INTO pagos_proveedores (compra_id, proveedor_id, monto, metodo_pago, usuario_id, notas)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (compra_id, proveedor_id, monto, metodo_pago, usuario_id, notas),
    )
    return cur.fetchone()["id"]


def listar_pagos_proveedores(cur, proveedor_id: int | None, compra_id: int | None,
                             limit: int) -> list[dict]:
    cur.execute(
        """SELECT pp.id, pp.compra_id, c.numero AS compra_numero, pp.proveedor_id,
                  COALESCE(pr.razon_social, c.proveedor) AS proveedor,
                  pp.monto, pp.metodo_pago, pp.notas, pp.fecha, u.nombre AS usuario
           FROM pagos_proveedores pp
           JOIN compras c ON c.id = pp.compra_id
           LEFT JOIN proveedores pr ON pr.id = pp.proveedor_id
           LEFT JOIN usuarios u ON u.id = pp.usuario_id
           WHERE (%(proveedor)s::int IS NULL OR pp.proveedor_id = %(proveedor)s::int)
             AND (%(compra)s::int IS NULL OR pp.compra_id = %(compra)s::int)
           ORDER BY pp.fecha DESC, pp.id DESC LIMIT %(limit)s""",
        {"proveedor": proveedor_id, "compra": compra_id, "limit": limit},
    )
    return filas_a_lista(cur.fetchall())
