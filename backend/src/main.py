"""ERP web para restaurante — punto de entrada único de la API (Flask).

Responsabilidad: crear la aplicación, aplicar la configuración de seguridad
(sesiones HttpOnly/SameSite=Lax, CSRF global, CORS con credenciales), registrar
los blueprints de src/apis, cerrar la conexión de BD al final de cada petición
e inicializar las tablas en el orden correcto.

Arquitectura por capas (patrón HaruNikkeiApp_Backend):
  apis/        → blueprints HTTP: leen la petición, validan con schemas y llaman a services
  services/    → reglas de negocio y transacciones
  repository/  → único lugar que ejecuta SQL (PostgreSQL/Neon vía base_repository)
  schemas/     → validación de entradas y catálogos, sin acceso a BD
  security/    → login_requerido / rol_requerido, CSRF, rate limiting, errores

Ejecución: `python app.py` (lanzador en backend/) o `python -m src.main` desde backend/.
"""
import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

BASE_DIR = Path(__file__).resolve().parent.parent      # backend/
# Antes de importar src.*: algunos módulos leen variables (p. ej. ZONA_HORARIA) al importarse.
load_dotenv(BASE_DIR / ".env")

from src.apis.auth_api import auth_bp  # noqa: E402
from src.apis.clientes_api import clientes_bp
from src.apis.compras_api import compras_bp
from src.apis.finanzas_api import finanzas_bp
from src.apis.inventario_api import inventario_bp
from src.apis.panel_api import panel_bp
from src.apis.productos_api import productos_bp
from src.apis.proveedores_api import proveedores_bp
from src.apis.reportes_api import reportes_bp
from src.apis.usuarios_api import usuarios_bp
from src.apis.ventas_api import ventas_bp
from src.repository import (clientes_repository, compras_repository, finanzas_repository,
                            inventario_repository, productos_repository,
                            proveedores_repository, usuarios_repository, ventas_repository)
from src.repository.base_repository import cerrar_conexion
from src.security.csrf import verificar_csrf

# ---- configuración ---------------------------------------------------------

SECRET_FILE = BASE_DIR / "data" / "secret_key"
(BASE_DIR / "data").mkdir(exist_ok=True)

FRONTEND_ORIGIN = os.environ.get("FRONTEND_ORIGIN", "http://localhost:4200")


def _load_secret_key() -> str:
    if SECRET_FILE.exists():
        return SECRET_FILE.read_text().strip()
    key = secrets.token_hex(32)
    SECRET_FILE.write_text(key)
    return key


app = Flask(__name__)
app.config.update(
    SECRET_KEY=_load_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=False,          # cambiar a True en producción con HTTPS
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

CORS(app, origins=[FRONTEND_ORIGIN], supports_credentials=True)

# CSRF en todas las peticiones POST/PUT/DELETE/PATCH (ver security/csrf.py).
app.before_request(verificar_csrf)
# Conexión por petición en flask.g: se cierra siempre al terminar el contexto.
app.teardown_appcontext(cerrar_conexion)

for bp in (auth_bp, usuarios_bp, panel_bp, ventas_bp, productos_bp, inventario_bp,
           compras_bp, clientes_bp, proveedores_bp, finanzas_bp, reportes_bp):
    app.register_blueprint(bp)


# ---- inicialización de tablas ------------------------------------------------

def init_db() -> None:
    """Crea/migra todas las tablas. Orden obligatorio: usuarios → productos/ventas
    → tablas que los referencian."""
    usuarios_repository.init_usuarios()
    usuarios_repository.migrar_usuarios()   # rol, estado, email (compatible con cuentas existentes)
    ventas_repository.init_ventas()
    productos_repository.init_productos()
    inventario_repository.init_inventario()
    proveedores_repository.init_proveedores()
    compras_repository.init_compras()
    clientes_repository.init_clientes()
    finanzas_repository.init_finanzas()


init_db()


def run() -> None:
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=puerto, debug=True)


if __name__ == "__main__":
    run()
