"""ERP web para pequeños y medianos negocios — núcleo: autenticación."""
import os
import secrets
import sqlite3
import time
from datetime import timedelta
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "erp.db"
SECRET_FILE = DATA_DIR / "secret_key"


def load_secret_key() -> str:
    if SECRET_FILE.exists():
        return SECRET_FILE.read_text().strip()
    key = secrets.token_hex(32)
    SECRET_FILE.write_text(key)
    return key


app = Flask(__name__)
app.config.update(
    SECRET_KEY=load_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)

# ---------------------------------------------------------------- base de datos

def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
                ultimo_acceso TEXT
            )"""
        )
        db.execute(
            """CREATE TABLE IF NOT EXISTS productos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                codigo TEXT UNIQUE,
                nombre TEXT NOT NULL,
                categoria TEXT NOT NULL DEFAULT '',
                precio REAL NOT NULL DEFAULT 0,
                costo REAL NOT NULL DEFAULT 0,
                stock INTEGER NOT NULL DEFAULT 0,
                stock_minimo INTEGER NOT NULL DEFAULT 0,
                creado_en TEXT DEFAULT CURRENT_TIMESTAMP,
                actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )


def hay_usuarios() -> bool:
    return get_db().execute("SELECT 1 FROM usuarios LIMIT 1").fetchone() is not None

# ---------------------------------------------------------------- seguridad

def csrf_token() -> str:
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def verificar_csrf():
    if request.method == "POST":
        token = request.form.get("_csrf", "")
        if not token or not secrets.compare_digest(token, session.get("_csrf", "")):
            abort(400, "Token de seguridad inválido. Recarga la página.")


# Límite de intentos fallidos por IP (en memoria)
INTENTOS: dict[str, list[float]] = {}
MAX_INTENTOS, VENTANA = 5, 300  # 5 intentos cada 5 minutos


def bloqueado(ip: str) -> bool:
    ahora = time.time()
    INTENTOS[ip] = [t for t in INTENTOS.get(ip, []) if ahora - t < VENTANA]
    return len(INTENTOS[ip]) >= MAX_INTENTOS


def login_requerido(vista):
    @wraps(vista)
    def envoltura(*args, **kwargs):
        if "usuario_id" not in session:
            return redirect(url_for("login", next=request.path))
        return vista(*args, **kwargs)
    return envoltura

# ---------------------------------------------------------------- rutas

@app.route("/")
def inicio():
    if not hay_usuarios():
        return redirect(url_for("configuracion_inicial"))
    if "usuario_id" not in session:
        return redirect(url_for("login"))
    return redirect(url_for("panel"))


@app.route("/configuracion-inicial", methods=["GET", "POST"])
def configuracion_inicial():
    """Solo disponible mientras no exista ningún usuario: crea el administrador."""
    if hay_usuarios():
        return redirect(url_for("login"))
    if request.method == "POST":
        nombre = request.form.get("nombre", "").strip()
        usuario = request.form.get("usuario", "").strip().lower()
        clave = request.form.get("password", "")
        clave2 = request.form.get("password2", "")
        error = None
        if not nombre or not usuario:
            error = "Completa todos los campos."
        elif len(clave) < 8:
            error = "La contraseña debe tener al menos 8 caracteres."
        elif clave != clave2:
            error = "Las contraseñas no coinciden."
        if error:
            flash(error, "error")
        else:
            db = get_db()
            db.execute(
                "INSERT INTO usuarios (usuario, nombre, password_hash) VALUES (?, ?, ?)",
                (usuario, nombre, generate_password_hash(clave)),
            )
            db.commit()
            flash("Cuenta creada. Ya puedes iniciar sesión.", "ok")
            return redirect(url_for("login"))
    return render_template("setup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if not hay_usuarios():
        return redirect(url_for("configuracion_inicial"))
    if "usuario_id" in session:
        return redirect(url_for("panel"))
    if request.method == "POST":
        ip = request.remote_addr or "?"
        if bloqueado(ip):
            flash("Demasiados intentos fallidos. Espera unos minutos.", "error")
            return render_template("login.html"), 429
        usuario = request.form.get("usuario", "").strip().lower()
        clave = request.form.get("password", "")
        db = get_db()
        fila = db.execute("SELECT * FROM usuarios WHERE usuario = ?", (usuario,)).fetchone()
        if fila and check_password_hash(fila["password_hash"], clave):
            INTENTOS.pop(ip, None)
            session.clear()
            session.permanent = bool(request.form.get("recordar"))
            session["usuario_id"] = fila["id"]
            session["nombre"] = fila["nombre"]
            db.execute("UPDATE usuarios SET ultimo_acceso = CURRENT_TIMESTAMP WHERE id = ?", (fila["id"],))
            db.commit()
            destino = request.args.get("next", "")
            if not destino.startswith("/") or destino.startswith("//"):
                destino = url_for("panel")
            return redirect(destino)
        INTENTOS.setdefault(ip, []).append(time.time())
        flash("Usuario o contraseña incorrectos.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Sesión cerrada.", "ok")
    return redirect(url_for("login"))


MODULOS = [
    ("panel", "Panel", "M3 13h8V3H3zm0 8h8v-6H3zm10 0h8V11h-8zm0-18v6h8V3z"),
    ("ventas", "Ventas", "M7 18c-1.1 0-2 .9-2 2s.9 2 2 2 2-.9 2-2-.9-2-2-2zM1 2v2h2l3.6 7.59-1.35 2.45C4.52 15.37 5.48 17 7 17h12v-2H7l1.1-2h7.45c.75 0 1.41-.41 1.75-1.03L21.7 4H5.21l-.94-2H1z"),
    ("inventario", "Inventario", "M20 2H4c-1 0-2 .9-2 2v3.01c0 .72.43 1.34 1 1.69V20c0 1.1 1.1 2 2 2h14c.9 0 2-.9 2-2V8.7c.57-.35 1-.97 1-1.69V4c0-1.1-1-2-2-2zm-5 12H9v-2h6v2zm5-7H4V4h16v3z"),
    ("clientes", "Clientes", "M16 11c1.66 0 2.99-1.34 2.99-3S17.66 5 16 5s-3 1.34-3 3 1.34 3 3 3zm-8 0c1.66 0 2.99-1.34 2.99-3S9.66 5 8 5 5 6.34 5 8s1.34 3 3 3zm0 2c-2.33 0-7 1.17-7 3.5V19h14v-2.5c0-2.33-4.67-3.5-7-3.5zm8 0c-.29 0-.62.02-.97.05 1.16.84 1.97 1.97 1.97 3.45V19h6v-2.5c0-2.33-4.67-3.5-7-3.5z"),
    ("compras", "Compras y proveedores", "M19 7h-3V6a4 4 0 0 0-8 0v1H5a1 1 0 0 0-1 1v11a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3V8a1 1 0 0 0-1-1zm-9-1a2 2 0 0 1 4 0v1h-4V6z"),
    ("finanzas", "Finanzas", "M11.8 10.9c-2.27-.59-3-1.2-3-2.15 0-1.09 1.01-1.85 2.7-1.85 1.78 0 2.44.85 2.5 2.1h2.21c-.07-1.72-1.12-3.3-3.21-3.81V3h-3v2.16c-1.94.42-3.5 1.68-3.5 3.61 0 2.31 1.91 3.46 4.7 4.13 2.5.6 3 1.48 3 2.41 0 .69-.49 1.79-2.7 1.79-2.06 0-2.87-.92-2.98-2.1h-2.2c.12 2.19 1.76 3.42 3.68 3.83V21h3v-2.15c1.95-.37 3.5-1.5 3.5-3.55 0-2.84-2.43-3.81-4.7-4.4z"),
    ("reportes", "Reportes", "M19 3H5c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h14c1.1 0 2-.9 2-2V5c0-1.1-.9-2-2-2zM9 17H7v-7h2v7zm4 0h-2V7h2v10zm4 0h-2v-4h2v4z"),
    ("configuracion", "Configuración", "M19.14 12.94c.04-.3.06-.61.06-.94 0-.32-.02-.64-.07-.94l2.03-1.58a.49.49 0 0 0 .12-.61l-1.92-3.32a.49.49 0 0 0-.59-.22l-2.39.96c-.5-.38-1.03-.7-1.62-.94l-.36-2.54a.48.48 0 0 0-.48-.41h-3.84c-.24 0-.43.17-.47.41l-.36 2.54c-.59.24-1.13.57-1.62.94l-2.39-.96a.49.49 0 0 0-.59.22L2.74 8.87c-.12.21-.08.47.12.61l2.03 1.58c-.05.3-.09.63-.09.94s.02.64.07.94l-2.03 1.58a.49.49 0 0 0-.12.61l1.92 3.32c.12.22.37.29.59.22l2.39-.96c.5.38 1.03.7 1.62.94l.36 2.54c.05.24.24.41.48.41h3.84c.24 0 .44-.17.47-.41l.36-2.54c.59-.24 1.13-.56 1.62-.94l2.39.96c.22.08.47 0 .59-.22l1.92-3.32c.12-.22.07-.47-.12-.61l-2.01-1.58zM12 15.6c-1.98 0-3.6-1.62-3.6-3.6s1.62-3.6 3.6-3.6 3.6 1.62 3.6 3.6-1.62 3.6-3.6 3.6z"),
]
app.jinja_env.globals["MODULOS"] = MODULOS


@app.route("/panel")
@login_requerido
def panel():
    total_productos = get_db().execute("SELECT COUNT(*) FROM productos").fetchone()[0]
    return render_template("panel.html", activo="panel", total_productos=total_productos)

# ---------------------------------------------------------------- inventario

CAMPOS_PRODUCTO = ("codigo", "nombre", "categoria", "precio", "costo", "stock", "stock_minimo")


def leer_producto(form) -> tuple[dict, str | None]:
    """Valida el formulario de producto. Devuelve (datos, error)."""
    datos = {c: form.get(c, "").strip() for c in CAMPOS_PRODUCTO}
    if not datos["nombre"]:
        return datos, "El nombre es obligatorio."
    try:
        for c in ("precio", "costo"):
            datos[c] = round(float((datos[c] or "0").replace(",", ".")), 2)
        for c in ("stock", "stock_minimo"):
            datos[c] = int(datos[c] or "0")
    except ValueError:
        return datos, "Precio, costo y existencias deben ser números."
    if min(datos["precio"], datos["costo"], datos["stock"], datos["stock_minimo"]) < 0:
        return datos, "Los valores numéricos no pueden ser negativos."
    datos["codigo"] = datos["codigo"] or None
    return datos, None


def obtener_producto(pid: int) -> sqlite3.Row:
    fila = get_db().execute("SELECT * FROM productos WHERE id = ?", (pid,)).fetchone()
    if fila is None:
        abort(404)
    return fila


@app.route("/inventario")
@login_requerido
def inventario():
    q = request.args.get("q", "").strip()
    sql, args = "SELECT * FROM productos", []
    if q:
        sql += " WHERE nombre LIKE ? OR codigo LIKE ? OR categoria LIKE ?"
        args = [f"%{q}%"] * 3
    productos = get_db().execute(sql + " ORDER BY nombre COLLATE NOCASE", args).fetchall()
    return render_template("inventario.html", activo="inventario", productos=productos, q=q)


@app.route("/inventario/nuevo", methods=["GET", "POST"])
@app.route("/inventario/<int:pid>/editar", methods=["GET", "POST"])
@login_requerido
def producto_form(pid=None):
    producto = obtener_producto(pid) if pid else None
    datos = dict(producto) if producto else {}
    if request.method == "POST":
        datos, error = leer_producto(request.form)
        if not error:
            db = get_db()
            try:
                if producto:
                    db.execute(
                        """UPDATE productos SET codigo=?, nombre=?, categoria=?, precio=?, costo=?,
                           stock=?, stock_minimo=?, actualizado_en=CURRENT_TIMESTAMP WHERE id=?""",
                        (*[datos[c] for c in CAMPOS_PRODUCTO], pid),
                    )
                else:
                    db.execute(
                        f"INSERT INTO productos ({', '.join(CAMPOS_PRODUCTO)}) VALUES ({', '.join('?' * len(CAMPOS_PRODUCTO))})",
                        [datos[c] for c in CAMPOS_PRODUCTO],
                    )
                db.commit()
            except sqlite3.IntegrityError:
                error = "Ya existe otro producto con ese código."
            else:
                flash(f"Producto «{datos['nombre']}» {'actualizado' if producto else 'añadido'}.", "ok")
                return redirect(url_for("inventario"))
        flash(error, "error")
    return render_template("producto_form.html", activo="inventario", producto=producto, datos=datos)


@app.route("/inventario/<int:pid>/eliminar", methods=["POST"])
@login_requerido
def producto_eliminar(pid):
    producto = obtener_producto(pid)
    db = get_db()
    db.execute("DELETE FROM productos WHERE id = ?", (pid,))
    db.commit()
    flash(f"Producto «{producto['nombre']}» eliminado.", "ok")
    return redirect(url_for("inventario"))


@app.route("/modulo/<nombre>")
@login_requerido
def modulo(nombre):
    titulos = {m[0]: m[1] for m in MODULOS}
    if nombre not in titulos or nombre == "panel":
        abort(404)
    if nombre == "inventario":
        return redirect(url_for("inventario"))
    return render_template("proximamente.html", activo=nombre, titulo=titulos[nombre])


init_db()

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 5000))
    app.run(host="127.0.0.1", port=puerto, debug=True)
