"""Lógica de negocio de cuentas de usuario: setup, login, registro y roles.

Trasladado desde auth_registro.py (registrar_cuenta, RegistroDuplicado),
auth_roles.py (asignar_rol, cambiar_estado, listar_usuarios, rol_de_usuario) y
la parte de BD de auth_rutas.py (setup y login). La sesión HTTP, el CSRF y el
rate limiting se gestionan en apis/auth_api.py y security/.

Reglas de asignación de rol:
  1. La primera cuenta del sistema (setup o primer registro) es Administrador y
     queda activa.
  2. Toda cuenta creada después desde "Crear cuenta" queda 'pendiente' y SIN rol:
     no puede iniciar sesión. El rol solicitado es sólo informativo.
  3. Un Administrador asigna el rol definitivo (eso activa la cuenta) y puede
     desactivarla o reactivarla. Nadie puede cambiar su propio rol ni su propio
     estado, de modo que siempre queda al menos un Administrador activo.
Un advisory lock de transacción serializa los registros para que dos
solicitudes simultáneas no puedan ser ambas "primer usuario".
"""
from werkzeug.security import check_password_hash, generate_password_hash

from src.repository import usuarios_repository as repo
from src.repository.base_repository import ErrorDuplicado, cursor, transaccion
from src.schemas.usuario_schema import ESTADOS_ASIGNABLES, ROL_ADMIN, ROLES


class RegistroDuplicado(Exception):
    """El usuario o el email ya existen. `campos` = {campo: mensaje}."""

    def __init__(self, campos: dict[str, str]):
        super().__init__("Cuenta duplicada.")
        self.campos = campos


# ---- consultas -----------------------------------------------------------------

def hay_usuarios() -> bool:
    return repo.hay_usuarios(cursor())


def rol_de_usuario(usuario_id: int) -> dict | None:
    """{'rol', 'estado'} vigentes leídos de la BD, o None si no existe."""
    return repo.rol_de_usuario(cursor(), usuario_id)


def listar_usuarios(estado: str | None = None) -> list[dict]:
    return repo.listar(cursor(), estado)


# ---- setup inicial y login ------------------------------------------------------

def crear_cuenta_inicial(datos: dict) -> None:
    """Primer usuario del sistema: Administrador activo (hash por defecto de werkzeug)."""
    with transaccion() as cur:
        repo.insertar_setup(cur, datos["usuario"], datos["nombre"],
                            generate_password_hash(datos["password"]), ROL_ADMIN)


def verificar_credenciales(usuario: str, clave: str) -> dict | None:
    """Fila del usuario si la contraseña es correcta; None en otro caso."""
    fila = repo.buscar_por_usuario(cursor(), usuario)
    if fila and check_password_hash(fila["password_hash"], clave):
        return fila
    return None


def registrar_acceso(usuario_id: int) -> None:
    with transaccion() as cur:
        repo.marcar_ultimo_acceso(cur, usuario_id)


# ---- registro ("Crear cuenta") -----------------------------------------------------

def _duplicados(cur, usuario: str, email: str) -> dict[str, str]:
    campos: dict[str, str] = {}
    if repo.existe_usuario(cur, usuario):
        campos["usuario"] = "Ese nombre de usuario ya está en uso."
    if repo.existe_email(cur, email):
        campos["email"] = "Ya existe una cuenta con ese correo."
    return campos


def registrar_cuenta(datos: dict) -> dict:
    """Crea la cuenta y confirma la transacción. Lanza RegistroDuplicado."""
    with transaccion() as cur:
        repo.bloquear_registro(cur)

        duplicados = _duplicados(cur, datos["usuario"], datos["email"])
        if duplicados:
            raise RegistroDuplicado(duplicados)

        primera_cuenta = not repo.hay_usuarios(cur)
        rol, estado = (ROL_ADMIN, "activo") if primera_cuenta else (None, "pendiente")

        try:
            nuevo_id = repo.insertar_registro(
                cur, datos, generate_password_hash(datos["password"], method="scrypt"),
                rol, estado)
        except ErrorDuplicado:
            # Red de seguridad ante filas creadas por otra vía (p. ej. /api/setup).
            raise RegistroDuplicado({"usuario": "El usuario o el correo ya están registrados."})

    if primera_cuenta:
        mensaje = "Cuenta de administrador creada. Ya puedes iniciar sesión."
    else:
        mensaje = ("Cuenta creada. Un administrador debe asignarte un rol "
                   "antes de que puedas iniciar sesión.")
    return {
        "ok": True,
        "id": nuevo_id,
        "usuario": datos["usuario"],
        "rol": rol,
        "estado": estado,
        "requiere_aprobacion": not primera_cuenta,
        "mensaje": mensaje,
    }


# ---- gestión de usuarios (sólo Administrador) -----------------------------------

def _no_es_uno_mismo(actor_id: int, usuario_id: int, accion: str) -> None:
    if actor_id == usuario_id:
        raise ValueError(f"No puedes cambiar tu propio {accion}.")


def asignar_rol(actor_id: int, usuario_id: int, rol) -> dict:
    """Asigna el rol y activa la cuenta (aprobación de una cuenta pendiente)."""
    if not isinstance(rol, str) or rol not in ROLES:
        raise ValueError("Rol no válido.")
    _no_es_uno_mismo(actor_id, usuario_id, "rol")
    with transaccion() as cur:
        usuario = repo.actualizar_rol(cur, usuario_id, rol)
        if usuario is None:
            raise LookupError("Usuario no encontrado.")
    return {"ok": True, "usuario": usuario}


def cambiar_estado(actor_id: int, usuario_id: int, estado) -> dict:
    """Activa o desactiva una cuenta. Activar exige que ya tenga rol."""
    if estado not in ESTADOS_ASIGNABLES:
        raise ValueError("Estado no válido: usa 'activo' o 'inactivo'.")
    _no_es_uno_mismo(actor_id, usuario_id, "estado")
    with transaccion() as cur:
        info = repo.rol_de_usuario(cur, usuario_id)
        if not info:
            raise LookupError("Usuario no encontrado.")
        if estado == "activo" and not info["rol"]:
            raise ValueError("Asigna un rol antes de activar la cuenta.")
        usuario = repo.actualizar_estado(cur, usuario_id, estado)
    return {"ok": True, "usuario": usuario}
