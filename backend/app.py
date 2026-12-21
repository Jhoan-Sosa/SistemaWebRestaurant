"""ERP web para restaurante — punto de entrada y configuración central.

Responsabilidad: crear la aplicación Flask, registrar blueprints,
configurar seguridad (CSRF, sesiones, CORS) y definir los endpoints
de autenticación y navegación.

La lógica de ventas (RF-05) vive en ventas_rutas.py y sus módulos auxiliares.
Inventario y productos: inventario_rutas.py.
Clientes (RF-07): clientes_rutas.py.
Compras y proveedores: compras_rutas.py (órdenes, recepción) y proveedores_rutas.py.
Finanzas (RF-09): finanzas_rutas.py. Reportes (RF-10): reportes_rutas.py.
La conexión a BD (PostgreSQL/Neon) se gestiona en db.py.
"""
import os
import secrets
import time
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, g, jsonify, request, session
from flask_cors import CORS
from werkzeug.security import check_password_hash, generate_password_hash

from auth import login_requerido
from db import get_db
from ventas_rutas import ventas_bp
from inventario_rutas import inventario_bp
from compras_rutas import compras_bp
from clientes_rutas import clientes_bp
from proveedores_rutas import proveedores_bp
from finanzas_rutas import finanzas_bp
from reportes_rutas import reportes_bp
from panel_indicadores import calcular_kpis
import ventas_modelo
import productos_modelo
import inventario_modelo
import compras_modelo
import clientes_modelo
import proveedores_modelo
import finanzas_modelo

# ---- configuración ---------------------------------------------------

BASE_DIR    = Path(__file__).resolve().parent
SECRET_FILE = BASE_DIR / "data" / "secret_key"
(BASE_DIR / "data").mkdir(exist_ok=True)

load_dotenv(BASE_DIR / ".env")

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
app.register_blueprint(ventas_bp)
app.register_blueprint(inventario_bp)
app.register_blueprint(compras_bp)
app.register_blueprint(clientes_bp)
app.register_blueprint(proveedores_bp)
app.register_blueprint(finanzas_bp)
app.register_blueprint(reportes_bp)

# ---- BD: teardown por request ----------------------------------------

@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()

# ---- inicialización de tablas ----------------------------------------

def init_db() -> None:
    """Crea la tabla usuarios. ventas_modelo.init_ventas() crea el resto."""
    from db import nueva_conexion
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

# ---- utilidades de sesión --------------------------------------------

def hay_usuarios() -> bool:
    cur = get_db().cursor()
    cur.execute("SELECT 1 FROM usuarios LIMIT 1")
    return cur.fetchone() is not None

# ---- CSRF ------------------------------------------------------------
# Flujo: GET /api/estado devuelve csrf_token → Angular lo guarda
# y lo envía en X-CSRF-Token en cada POST/PUT/DELETE/PATCH.

def get_csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


@app.before_request
def verificar_csrf():
    if request.method not in ("POST", "PUT", "DELETE", "PATCH"):
        return
    expected = session.get("_csrf", "")
    if not expected:
        return jsonify({"error": "Sin sesión CSRF. Llama primero a GET /api/estado."}), 400
    token = request.headers.get("X-CSRF-Token", "")
    if not token and request.is_json:
        token = (request.get_json(silent=True) or {}).get("_csrf", "")
    if not token or not secrets.compare_digest(token, expected):
        return jsonify({"error": "Token de seguridad inválido."}), 400

# ---- rate limiting en memoria ----------------------------------------

INTENTOS: dict[str, list[float]] = {}
MAX_INTENTOS, VENTANA = 5, 300   # 5 intentos en 5 min


def bloqueado(ip: str) -> bool:
    ahora = time.time()
    INTENTOS[ip] = [t for t in INTENTOS.get(ip, []) if ahora - t < VENTANA]
    return len(INTENTOS[ip]) >= MAX_INTENTOS

# ---- módulos de navegación -------------------------------------------

MODULOS = [
    {"clave": "panel",
     "nombre": "Panel",
     "icono": "M3 13h8V3H3zm0 8h8v-6H3zm10 0h8V11h-8zm0-18v6h8V3z"},
    {"clave": "ventas",
     "nombre": "Ventas",
     "icono": "M7 18c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zM1 2v2h2l3.6 7.59-1.35 2.45C4.52 15.37 5.48 17 7 17h12v-2H7l1.1-2h7.45c.75 0 1.41-.41 1.75-1.03L21.7 4H5.21l-.94-2H1z"},
    {"clave": "inventario",
     "nombre": "Inventario",
     "icono": "M20 2H4c-1 0-2 .9-2 2v3.01c0 .72.43 1.34 1 1.69V20c0 1.1 1.1 2 2 2h14c.9 0 2-.9 2-2V8.7c.57-.35 1-.97 1-1.69V4c0-1.1-1-2-2-2zm-5 12H9v-2h6v2zm5-7H4V4h16v3z"},
    {"clave": "clientes",
     "nombre": "Clientes",
     "icono": "M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"},
    {"clave": "compras",
     "nombre": "Compras y proveedores",
     "icono": "M19 7h-3V6a4 4 0 0 0-8 0v1H5a1 1 0 0 0-1 1v11a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3V8a1 1 0 0 0-1-1zm-9-1a2 2 0 0 1 4 0v1h-4V6z"},
    {"clave": "finanzas",
     "nombre": "Finanzas",
     "icono": "M11.8 10.9c-2.27-.59-3-1.2-3-2.15 0-1.09 1.01-1.85 2.7-1.85 1.78 0 2.44.85 2.5 2.1h2.21c-.07-1.72-1.12-3.3-3.21-3.81V3h-3v2.16c-1.94.42-3.5 1.68-3.5 3.61 0 2.31 1.91 3.46 4.7 4.13 2.5.6 3 1.48 3 2.41 0 .69-.49 1.79-2.7 1.79-2.06 0-2.87-.92-2.98-2.1h-2.2c.12 2.19 1.76 3.42 3.68 3.83V21h3v-2.15c1.95-.37 3.5-1.5 3.5-3.55 0-2.84-2.43-3.81-4.7-4.4z"},
    {"clave": "reportes",
     "nombre": "Reportes",
     "icono": "M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zM9 17H7v-7h2v7zm4 0h-2V7h2v10zm4 0h-2v-4h2v4z"},
    {"clave": "configuracion",
     "nombre": "Configuración",
     "icono": "M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58a.49.49 0 0 0 .12-.61l-1.92-3.32a.49.49 0 0 0-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.48.48 0 0 0-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.49.49 0 0 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58a.49.49 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"},
]

# Módulos con implementación propia (blueprint + componente Angular).
# Los demás siguen usando el placeholder /api/modulo/<nombre> ("próximamente").
MODULOS_IMPLEMENTADOS = ("panel", "ventas", "inventario", "clientes",
                         "compras", "finanzas", "reportes")
MODULOS_VALIDOS = {m["clave"] for m in MODULOS if m["clave"] not in MODULOS_IMPLEMENTADOS}

# ---- endpoints principales -------------------------------------------

@app.route("/api/estado")
def estado():
    csrf = get_csrf_token()
    return jsonify({
        "tiene_usuarios": hay_usuarios(),
        "autenticado":    "usuario_id" in session,
        "nombre":         session.get("nombre"),
        "csrf_token":     csrf,
    })


@app.route("/api/setup", methods=["POST"])
def setup():
    if hay_usuarios():
        return jsonify({"error": "El sistema ya está configurado."}), 403
    data    = request.get_json(silent=True) or {}
    nombre  = data.get("nombre",    "").strip()
    usuario = data.get("usuario",   "").strip().lower()
    clave   = data.get("password",  "")
    clave2  = data.get("password2", "")
    if not nombre or not usuario:
        return jsonify({"error": "Completa todos los campos."}), 422
    if len(clave) < 8:
        return jsonify({"error": "La contraseña debe tener al menos 8 caracteres."}), 422
    if clave != clave2:
        return jsonify({"error": "Las contraseñas no coinciden."}), 422
    db  = get_db()
    cur = db.cursor()
    cur.execute(
        "INSERT INTO usuarios (usuario, nombre, password_hash) VALUES (%s, %s, %s)",
        (usuario, nombre, generate_password_hash(clave)),
    )
    db.commit()
    return jsonify({"ok": True, "mensaje": "Cuenta creada. Ya puedes iniciar sesión."})


@app.route("/api/login", methods=["POST"])
def login():
    ip = request.remote_addr or "?"
    if bloqueado(ip):
        return jsonify({"error": "Demasiados intentos fallidos. Espera unos minutos."}), 429
    data     = request.get_json(silent=True) or {}
    usuario  = data.get("usuario",  "").strip().lower()
    clave    = data.get("password", "")
    recordar = bool(data.get("recordar", False))
    db  = get_db()
    cur = db.cursor()
    cur.execute("SELECT * FROM usuarios WHERE usuario = %s", (usuario,))
    fila = cur.fetchone()
    if fila and check_password_hash(fila["password_hash"], clave):
        INTENTOS.pop(ip, None)
        session.clear()
        session.permanent = recordar
        session["usuario_id"] = fila["id"]
        session["nombre"]     = fila["nombre"]
        cur.execute("UPDATE usuarios SET ultimo_acceso = NOW() WHERE id = %s", (fila["id"],))
        db.commit()
        csrf = get_csrf_token()
        return jsonify({"ok": True, "nombre": fila["nombre"], "csrf_token": csrf})
    INTENTOS.setdefault(ip, []).append(time.time())
    return jsonify({"error": "Usuario o contraseña incorrectos."}), 401


@app.route("/api/logout", methods=["POST"])
@login_requerido
def logout():
    session.clear()
    return jsonify({"ok": True, "mensaje": "Sesión cerrada."})


@app.route("/api/panel")
@login_requerido
def panel():
    return jsonify({
        "nombre":  session.get("nombre"),
        "modulos": MODULOS,
        "kpis":    calcular_kpis(get_db().cursor()),
    })


@app.route("/api/modulo/<nombre>")
@login_requerido
def modulo(nombre):
    if nombre not in MODULOS_VALIDOS:
        return jsonify({"error": "Módulo no encontrado."}), 404
    titulos = {m["clave"]: m["nombre"] for m in MODULOS}
    return jsonify({
        "clave":      nombre,
        "titulo":     titulos.get(nombre, nombre),
        "disponible": False,
        "mensaje":    "Este módulo estará disponible próximamente.",
    })


# ---- arranque --------------------------------------------------------

# Orden obligatorio: usuarios → productos/ventas → tablas que los referencian.
init_db()
ventas_modelo.init_ventas()
productos_modelo.init_productos()
inventario_modelo.init_inventario()
proveedores_modelo.init_proveedores()
compras_modelo.init_compras()
clientes_modelo.init_clientes()
finanzas_modelo.init_finanzas()

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=puerto, debug=True)
