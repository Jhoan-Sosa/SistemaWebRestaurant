"""Acceso a datos de la tabla `usuarios` (cuentas, roles y estados).

Trasladado desde:
  app.py init_db()          → init_usuarios (CREATE TABLE usuarios)
  auth_modelo.py            → migrar_usuarios (columnas rol/estado/email + CHECKs)
  auth_registro.py          → hay_usuarios, duplicados, insertar_registro
  auth_roles.py             → rol_de_usuario, listar, actualizar_rol, actualizar_estado
  auth_rutas.py (en línea)  → insertar_setup, buscar_por_usuario, marcar_ultimo_acceso

Columnas añadidas por la migración (sin perder datos, idempotente):
  rol             TEXT  NULL     → uno de usuario_schema.ROLES (NULL = sin asignar)
  rol_solicitado  TEXT  NULL     → rol pedido al registrarse (informativo)
  estado          TEXT  NOT NULL → 'pendiente' | 'activo' | 'inactivo'
  email           TEXT  NULL     → único sin distinguir mayúsculas
Las cuentas previas a la migración reciben rol 'administrador' y estado
'activo'; el DEFAULT de `estado` pasa a 'pendiente' después de rellenarlas.
"""
from src.repository.base_repository import fila_a_dict, filas_a_lista, nueva_conexion
from src.schemas.usuario_schema import ESTADOS_CUENTA, ROLES

LOCK_MIGRACION_USUARIOS = 731_001
LOCK_REGISTRO = 731_002

COLUMNAS_PUBLICAS = """id, usuario, nombre, email, rol, rol_solicitado, estado,
                       creado_en, ultimo_acceso"""


# ---- DDL ---------------------------------------------------------------------

def init_usuarios() -> None:
    """Crea la tabla usuarios (antes app.init_db)."""
    conn = nueva_conexion()
    cur  = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id            SERIAL PRIMARY KEY,
            usuario       TEXT UNIQUE NOT NULL,
            nombre        TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            creado_en     TIMESTAMPTZ DEFAULT NOW(),
            ultimo_acceso TIMESTAMPTZ
        )
    """)
    conn.close()


def _lista_sql(valores) -> str:
    # Valores fijos definidos en usuario_schema (no provienen del usuario).
    return ", ".join(f"'{v}'" for v in valores)


def _agregar_check(cur, nombre: str, condicion: str) -> None:
    cur.execute(
        "SELECT 1 FROM pg_constraint WHERE conname = %s AND conrelid = 'usuarios'::regclass",
        (nombre,),
    )
    if cur.fetchone() is None:
        cur.execute(f"ALTER TABLE usuarios ADD CONSTRAINT {nombre} CHECK ({condicion})")


def migrar_usuarios() -> None:
    conn = nueva_conexion()
    conn.autocommit = False
    try:
        cur = conn.cursor()
        cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_MIGRACION_USUARIOS,))
        cur.execute("""
            SELECT column_name FROM information_schema.columns
             WHERE table_schema = current_schema() AND table_name = 'usuarios'
        """)
        columnas = {fila[0] for fila in cur.fetchall()}

        if "rol" not in columnas:
            cur.execute("ALTER TABLE usuarios ADD COLUMN rol TEXT")
            cur.execute("UPDATE usuarios SET rol = 'administrador'")
        if "estado" not in columnas:
            cur.execute("ALTER TABLE usuarios ADD COLUMN estado TEXT NOT NULL DEFAULT 'activo'")
            cur.execute("ALTER TABLE usuarios ALTER COLUMN estado SET DEFAULT 'pendiente'")
        if "rol_solicitado" not in columnas:
            cur.execute("ALTER TABLE usuarios ADD COLUMN rol_solicitado TEXT")
        if "email" not in columnas:
            cur.execute("ALTER TABLE usuarios ADD COLUMN email TEXT")

        cur.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS usuarios_email_unico
                ON usuarios (LOWER(email)) WHERE email IS NOT NULL
        """)
        roles = _lista_sql(ROLES)
        _agregar_check(cur, "usuarios_rol_valido", f"rol IS NULL OR rol IN ({roles})")
        _agregar_check(cur, "usuarios_rol_solicitado_valido",
                       f"rol_solicitado IS NULL OR rol_solicitado IN ({roles})")
        _agregar_check(cur, "usuarios_estado_valido",
                       f"estado IN ({_lista_sql(ESTADOS_CUENTA)})")
        _agregar_check(cur, "usuarios_activo_con_rol", "estado <> 'activo' OR rol IS NOT NULL")
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


# ---- consultas ---------------------------------------------------------------

def hay_usuarios(cur) -> bool:
    cur.execute("SELECT 1 FROM usuarios LIMIT 1")
    return cur.fetchone() is not None


def bloquear_registro(cur) -> None:
    """Serializa los registros (advisory lock de transacción)."""
    cur.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK_REGISTRO,))


def existe_usuario(cur, usuario: str) -> bool:
    cur.execute("SELECT 1 FROM usuarios WHERE usuario = %s", (usuario,))
    return cur.fetchone() is not None


def existe_email(cur, email: str) -> bool:
    cur.execute("SELECT 1 FROM usuarios WHERE LOWER(email) = %s", (email,))
    return cur.fetchone() is not None


def buscar_por_usuario(cur, usuario: str):
    """Fila completa (incluye password_hash) o None. Sólo para el login."""
    cur.execute("SELECT * FROM usuarios WHERE usuario = %s", (usuario,))
    return cur.fetchone()


def rol_de_usuario(cur, usuario_id: int) -> dict | None:
    """{'rol', 'estado'} del usuario, o None si no existe."""
    cur.execute("SELECT rol, estado FROM usuarios WHERE id = %s", (usuario_id,))
    fila = cur.fetchone()
    return {"rol": fila["rol"], "estado": fila["estado"]} if fila else None


def listar(cur, estado: str | None = None) -> list[dict]:
    sql = f"SELECT {COLUMNAS_PUBLICAS} FROM usuarios"
    params: tuple = ()
    if estado in ESTADOS_CUENTA:
        sql += " WHERE estado = %s"
        params = (estado,)
    # Pendientes primero: son las cuentas que esperan una acción del administrador.
    sql += " ORDER BY (estado = 'pendiente') DESC, creado_en DESC"
    cur.execute(sql, params)
    return filas_a_lista(cur.fetchall())


# ---- escritura ---------------------------------------------------------------

def insertar_setup(cur, usuario: str, nombre: str, password_hash: str, rol: str) -> None:
    cur.execute(
        """INSERT INTO usuarios (usuario, nombre, password_hash, rol, estado)
           VALUES (%s, %s, %s, %s, 'activo')""",
        (usuario, nombre, password_hash, rol),
    )


def insertar_registro(cur, datos: dict, password_hash: str, rol, estado: str) -> int:
    cur.execute(
        """INSERT INTO usuarios (usuario, nombre, email, password_hash,
                                 rol, rol_solicitado, estado)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (datos["usuario"], datos["nombre"], datos["email"], password_hash,
         rol, datos["rol_solicitado"], estado),
    )
    return cur.fetchone()["id"]


def marcar_ultimo_acceso(cur, usuario_id: int) -> None:
    cur.execute("UPDATE usuarios SET ultimo_acceso = NOW() WHERE id = %s", (usuario_id,))


def actualizar_rol(cur, usuario_id: int, rol: str) -> dict | None:
    """Asigna el rol y activa la cuenta. None si el usuario no existe."""
    cur.execute(
        f"""UPDATE usuarios SET rol = %s, estado = 'activo'
             WHERE id = %s RETURNING {COLUMNAS_PUBLICAS}""",
        (rol, usuario_id),
    )
    fila = cur.fetchone()
    return fila_a_dict(fila) if fila else None


def actualizar_estado(cur, usuario_id: int, estado: str) -> dict:
    cur.execute(
        f"UPDATE usuarios SET estado = %s WHERE id = %s RETURNING {COLUMNAS_PUBLICAS}",
        (estado, usuario_id),
    )
    return fila_a_dict(cur.fetchone())
