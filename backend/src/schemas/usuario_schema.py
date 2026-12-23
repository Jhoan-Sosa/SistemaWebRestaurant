"""Catálogo de roles/estados de cuenta y validación de los formularios de acceso.

Trasladado desde auth_roles.py (ROLES, ROL_ADMIN, ROLES_SOLICITABLES,
ESTADOS_CUENTA, catalogo_roles) y auth_validaciones_registro.py
(validar_registro). Además contiene la validación del setup inicial, que antes
estaba en línea en auth_rutas.setup. No accede a la BD.

Reglas del registro ("Crear cuenta"):
  nombre          2–80 caracteres; letras, espacios, apóstrofo, punto o guion.
  usuario         3–30 caracteres; empieza con letra; minúsculas, dígitos, . _ -
                  (se convierte a minúsculas, igual que en el login).
  email           obligatorio, formato válido, máx. 120 (se guarda en minúsculas).
  password        8–128 caracteres, al menos una letra y un número, no puede
                  contener el nombre de usuario.
  password2       igual a password.
  rol_solicitado  opcional; uno de ROLES_SOLICITABLES (nunca 'administrador').
"""
import re

from src.schemas.comun_schema import RE_EMAIL, texto

ROLES: dict[str, dict[str, str]] = {
    "administrador": {"nombre": "Administrador",
                      "descripcion": "Control total: usuarios, roles y configuración del sistema."},
    "gerente":       {"nombre": "Gerente",
                      "descripcion": "Supervisa ventas, inventario, compras, finanzas y reportes."},
    "cajero":        {"nombre": "Cajero / Vendedor",
                      "descripcion": "Registra ventas y cobros y atiende a los clientes."},
    "almacenista":   {"nombre": "Almacenista",
                      "descripcion": "Gestiona productos, stock, movimientos y recepción de compras."},
    "contador":      {"nombre": "Contador",
                      "descripcion": "Consulta finanzas, caja, cuentas por cobrar/pagar y reportes."},
}
ROL_ADMIN = "administrador"
ROLES_SOLICITABLES = tuple(r for r in ROLES if r != ROL_ADMIN)
ESTADOS_CUENTA = ("pendiente", "activo", "inactivo")
ESTADOS_ASIGNABLES = ("activo", "inactivo")


def catalogo_roles(solo_solicitables: bool = False) -> list[dict]:
    claves = ROLES_SOLICITABLES if solo_solicitables else tuple(ROLES)
    return [{"clave": c, **ROLES[c]} for c in claves]


def nombre_rol(rol: str | None) -> str | None:
    return ROLES[rol]["nombre"] if rol in ROLES else None


# ---- setup inicial (primer usuario) --------------------------------------

def validar_setup(data: dict) -> tuple[str | None, dict]:
    """Devuelve (error, datos). Mismas reglas y mensajes que el setup original."""
    nombre  = data.get("nombre",    "").strip()
    usuario = data.get("usuario",   "").strip().lower()
    clave   = data.get("password",  "")
    clave2  = data.get("password2", "")
    datos = {"nombre": nombre, "usuario": usuario, "password": clave}
    if not nombre or not usuario:
        return "Completa todos los campos.", datos
    if len(clave) < 8:
        return "La contraseña debe tener al menos 8 caracteres.", datos
    if clave != clave2:
        return "Las contraseñas no coinciden.", datos
    return None, datos


# ---- login -----------------------------------------------------------------

def datos_login(data: dict) -> dict:
    return {
        "usuario":  data.get("usuario",  "").strip().lower(),
        "password": data.get("password", ""),
        "recordar": bool(data.get("recordar", False)),
    }


# ---- registro ("Crear cuenta") ---------------------------------------------

RE_USUARIO = re.compile(r"^[a-z][a-z0-9._-]{2,29}$")
SIMBOLOS_NOMBRE = set(" '.-")
MIN_CLAVE, MAX_CLAVE = 8, 128


def _validar_nombre(nombre: str) -> str | None:
    if not nombre:
        return "Ingresa tu nombre."
    if len(nombre) < 2 or len(nombre) > 80:
        return "El nombre debe tener entre 2 y 80 caracteres."
    if not all(c.isalpha() or c in SIMBOLOS_NOMBRE for c in nombre):
        return "El nombre sólo puede contener letras, espacios, apóstrofos, puntos o guiones."
    if sum(c.isalpha() for c in nombre) < 2:
        return "El nombre debe tener al menos 2 letras."
    return None


def _validar_usuario(usuario: str) -> str | None:
    if not usuario:
        return "Elige un nombre de usuario."
    if not RE_USUARIO.match(usuario):
        return ("El usuario debe tener entre 3 y 30 caracteres, empezar con una letra "
                "y usar sólo letras minúsculas, números, punto, guion o guion bajo.")
    return None


def _validar_email(email: str) -> str | None:
    if not email:
        return "Ingresa tu correo electrónico."
    if len(email) > 120 or not RE_EMAIL.match(email):
        return "El correo electrónico no tiene un formato válido."
    return None


def _validar_clave(clave: str, usuario: str) -> str | None:
    if not clave:
        return "Crea una contraseña."
    if len(clave) < MIN_CLAVE:
        return f"La contraseña debe tener al menos {MIN_CLAVE} caracteres."
    if len(clave) > MAX_CLAVE:
        return f"La contraseña no puede superar {MAX_CLAVE} caracteres."
    if not any(c.isalpha() for c in clave) or not any(c.isdigit() for c in clave):
        return "La contraseña debe combinar letras y números."
    if usuario and usuario in clave.lower():
        return "La contraseña no puede contener tu nombre de usuario."
    return None


def validar_registro(data: dict) -> tuple[dict, dict[str, str]]:
    """Devuelve (datos_limpios, errores_por_campo). Si errores está vacío, es válido."""
    clave = data.get("password", "")
    clave2 = data.get("password2", "")
    clave = clave if isinstance(clave, str) else ""
    clave2 = clave2 if isinstance(clave2, str) else ""

    datos = {
        "nombre":         " ".join(texto(data, "nombre").split()),
        "usuario":        texto(data, "usuario").lower(),
        "email":          texto(data, "email").lower(),
        "password":       clave,
        "rol_solicitado": texto(data, "rol_solicitado").lower() or None,
    }

    errores: dict[str, str] = {}
    for campo, error in (
        ("nombre",   _validar_nombre(datos["nombre"])),
        ("usuario",  _validar_usuario(datos["usuario"])),
        ("email",    _validar_email(datos["email"])),
        ("password", _validar_clave(clave, datos["usuario"])),
    ):
        if error:
            errores[campo] = error

    if not clave2:
        errores["password2"] = "Confirma tu contraseña."
    elif clave != clave2:
        errores["password2"] = "Las contraseñas no coinciden."

    if datos["rol_solicitado"] and datos["rol_solicitado"] not in ROLES_SOLICITABLES:
        errores["rol_solicitado"] = "Selecciona un rol válido de la lista."

    return datos, errores
