"""Acceso a datos de proveedores.

Trasladado desde proveedores_modelo.py (DDL) y del SQL de
proveedores_consulta.py, proveedores_registro.py, proveedores_eliminacion.py
y proveedores_compras.py.

Tabla:
  proveedores → razón social, RUC (opcional, único si se informa), contacto,
                teléfono, email, dirección, días de crédito, baja lógica.
Relaciones:
  proveedores.creado_por → usuarios(id)
  (ordenes_compra, recepciones_compra y pagos_proveedores → proveedores(id))
El saldo por pagar usa la subconsulta de finanzas_repository (no se duplica).
"""
from src.repository.base_repository import fila_a_dict, filas_a_lista, nueva_conexion
from src.repository.finanzas_repository import SQL_SALDO_PROVEEDOR
from src.schemas.proveedor_schema import CAMPOS_PROVEEDOR

_SELECT = f"""
    SELECT pr.id, pr.razon_social, pr.ruc, pr.contacto, pr.telefono, pr.email,
           pr.direccion, pr.dias_credito, pr.notas, pr.activo, pr.creado_en, pr.actualizado_en,
           {SQL_SALDO_PROVEEDOR.format(proveedor="pr.id")} AS saldo_por_pagar,
           (SELECT COUNT(*) FROM ordenes_compra oc
             WHERE oc.proveedor_id = pr.id AND oc.estado IN ('pendiente', 'parcial')) AS ordenes_abiertas
    FROM proveedores pr
"""


# ---- esquema ------------------------------------------------------------

def init_proveedores() -> None:
    conn = nueva_conexion()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS proveedores (
            id             SERIAL PRIMARY KEY,
            razon_social   TEXT NOT NULL,
            ruc            TEXT NOT NULL DEFAULT '',
            contacto       TEXT NOT NULL DEFAULT '',
            telefono       TEXT NOT NULL DEFAULT '',
            email          TEXT NOT NULL DEFAULT '',
            direccion      TEXT NOT NULL DEFAULT '',
            dias_credito   INTEGER NOT NULL DEFAULT 0 CHECK (dias_credito BETWEEN 0 AND 365),
            notas          TEXT NOT NULL DEFAULT '',
            activo         BOOLEAN NOT NULL DEFAULT TRUE,
            creado_por     INTEGER REFERENCES usuarios(id),
            creado_en      TIMESTAMPTZ DEFAULT NOW(),
            actualizado_en TIMESTAMPTZ DEFAULT NOW()
        )
    """)
    # El RUC es opcional, pero si se registra no puede repetirse
    cur.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_proveedores_ruc
        ON proveedores (ruc) WHERE ruc <> ''
    """)

    conn.close()


# ---- lectura ------------------------------------------------------------

def listar(cur, buscar: str | None, incluir_inactivos: bool, solo_con_saldo: bool) -> list[dict]:
    sql = f"SELECT * FROM ({_SELECT}) t WHERE 1=1"
    params: list = []
    if not incluir_inactivos:
        sql += " AND t.activo = TRUE"
    if buscar:
        sql += " AND (t.razon_social ILIKE %s OR t.ruc ILIKE %s OR t.contacto ILIKE %s)"
        patron = f"%{buscar}%"
        params += [patron, patron, patron]
    if solo_con_saldo:
        sql += " AND t.saldo_por_pagar > 0"
    sql += " ORDER BY t.activo DESC, t.razon_social"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


def obtener(cur, proveedor_id: int) -> dict | None:
    cur.execute(_SELECT + " WHERE pr.id = %s", (proveedor_id,))
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def resumen_compras(cur, proveedor_id: int) -> dict:
    cur.execute(
        """SELECT COUNT(*) AS compras, COALESCE(SUM(c.total), 0) AS total_comprado,
                  MAX(c.fecha) AS ultima_compra
           FROM recepciones_compra rc JOIN compras c ON c.id = rc.compra_id
           WHERE rc.proveedor_id = %s""",
        (proveedor_id,),
    )
    return fila_a_dict(cur.fetchone())


def historial_ordenes(cur, proveedor_id: int, limit: int) -> list[dict]:
    cur.execute(
        """SELECT id, numero, fecha, fecha_entrega, estado, condicion_pago, total
           FROM ordenes_compra WHERE proveedor_id = %s
           ORDER BY fecha DESC, id DESC LIMIT %s""",
        (proveedor_id, limit),
    )
    return filas_a_lista(cur.fetchall())


def historial_compras(cur, proveedor_id: int, limit: int) -> list[dict]:
    cur.execute(
        """SELECT c.id, c.numero, c.fecha, c.total, rc.condicion_pago, rc.fecha_vencimiento,
                  oc.numero AS orden_numero
           FROM recepciones_compra rc
           JOIN compras c ON c.id = rc.compra_id
           LEFT JOIN ordenes_compra oc ON oc.id = rc.orden_id
           WHERE rc.proveedor_id = %s
           ORDER BY c.fecha DESC, c.id DESC LIMIT %s""",
        (proveedor_id, limit),
    )
    return filas_a_lista(cur.fetchall())


def para_compra(cur, proveedor_id: int):
    """(id, razon_social, activo, dias_credito) del proveedor, o None."""
    cur.execute("SELECT id, razon_social, activo, dias_credito FROM proveedores WHERE id = %s",
                (proveedor_id,))
    return cur.fetchone()


def contar_ordenes_abiertas(cur, proveedor_id: int) -> int:
    cur.execute(
        """SELECT COUNT(*) AS n FROM ordenes_compra
           WHERE proveedor_id = %s AND estado IN ('pendiente', 'parcial')""",
        (proveedor_id,),
    )
    return cur.fetchone()["n"]


# ---- escritura ----------------------------------------------------------

def insertar(cur, usuario_id: int, datos: dict) -> int:
    """Lanza ErrorDuplicado si el RUC ya existe."""
    columnas = ", ".join(CAMPOS_PROVEEDOR)
    marcas = ", ".join(["%s"] * len(CAMPOS_PROVEEDOR))
    cur.execute(
        f"INSERT INTO proveedores ({columnas}, creado_por) VALUES ({marcas}, %s) RETURNING id",
        [datos[c] for c in CAMPOS_PROVEEDOR] + [usuario_id],
    )
    return cur.fetchone()["id"]


def bloquear_para_edicion(cur, proveedor_id: int):
    cur.execute(
        f"SELECT activo, {', '.join(CAMPOS_PROVEEDOR)} FROM proveedores WHERE id = %s FOR UPDATE",
        (proveedor_id,),
    )
    return cur.fetchone()


def actualizar(cur, proveedor_id: int, datos: dict) -> None:
    """Lanza ErrorDuplicado si el RUC ya existe en otro proveedor."""
    asignaciones = ", ".join(f"{c} = %s" for c in CAMPOS_PROVEEDOR)
    cur.execute(
        f"UPDATE proveedores SET {asignaciones}, actualizado_en = NOW() WHERE id = %s",
        [datos[c] for c in CAMPOS_PROVEEDOR] + [proveedor_id],
    )


def bloquear_estado(cur, proveedor_id: int):
    cur.execute("SELECT razon_social, activo FROM proveedores WHERE id = %s FOR UPDATE",
                (proveedor_id,))
    return cur.fetchone()


def dar_de_baja(cur, proveedor_id: int) -> None:
    cur.execute("UPDATE proveedores SET activo = FALSE, actualizado_en = NOW() WHERE id = %s",
                (proveedor_id,))


def reactivar(cur, proveedor_id: int):
    cur.execute(
        """UPDATE proveedores SET activo = TRUE, actualizado_en = NOW()
           WHERE id = %s RETURNING razon_social""",
        (proveedor_id,),
    )
    return cur.fetchone()
