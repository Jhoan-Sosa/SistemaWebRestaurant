"""Limitación de intentos en memoria (por IP). Trasladado sin cambios desde
auth_seguridad.py.

  Login:    5 intentos FALLIDOS en 5 minutos (INTENTOS, bloqueado,
            anotar_fallo_login, limpiar_login).
  Registro: 10 solicitudes en 15 minutos; cuenta todas, exitosas o no, para
            impedir la creación masiva de cuentas (registro_bloqueado,
            anotar_registro).
"""
import time

# ---- login -------------------------------------------------------------------

INTENTOS: dict[str, list[float]] = {}
MAX_INTENTOS, VENTANA = 5, 300   # 5 intentos en 5 min


def bloqueado(ip: str) -> bool:
    ahora = time.time()
    INTENTOS[ip] = [t for t in INTENTOS.get(ip, []) if ahora - t < VENTANA]
    return len(INTENTOS[ip]) >= MAX_INTENTOS


def anotar_fallo_login(ip: str) -> None:
    INTENTOS.setdefault(ip, []).append(time.time())


def limpiar_login(ip: str) -> None:
    INTENTOS.pop(ip, None)


# ---- registro ----------------------------------------------------------------

REGISTROS: dict[str, list[float]] = {}
MAX_REGISTROS, VENTANA_REGISTRO = 10, 900   # 10 solicitudes en 15 min


def registro_bloqueado(ip: str) -> bool:
    ahora = time.time()
    REGISTROS[ip] = [t for t in REGISTROS.get(ip, []) if ahora - t < VENTANA_REGISTRO]
    return len(REGISTROS[ip]) >= MAX_REGISTROS


def anotar_registro(ip: str) -> None:
    REGISTROS.setdefault(ip, []).append(time.time())
