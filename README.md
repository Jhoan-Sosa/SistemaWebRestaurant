# Gestor — ERP web para pequeños negocios

ERP que se usa desde el navegador. Hecho con Python (Flask) y SQLite.

## Cómo ejecutarlo

1. Instala Python 3.11 o superior.
2. Instala las dependencias:
   ```
   python -m pip install -r requirements.txt
   ```
3. Arranca el servidor:
   ```
   python app.py
   ```
   (En Windows también puedes hacer doble clic en `iniciar.bat`.)
4. Abre http://localhost:5000

La primera vez te pedirá crear la cuenta de administrador. La base de datos
y la clave secreta se guardan en `data/`, que **no** se sube al repositorio:
cada persona tiene sus propios datos locales.

## Estructura

- `app.py` — servidor, base de datos, autenticación y rutas.
- `templates/` — pantallas HTML (Jinja2).
- `static/` — estilos.

## Estado

- [x] Inicio de sesión (un solo usuario administrador)
- [x] Panel principal y menú de módulos
- [x] Inventario: añadir, editar, quitar y buscar productos (con aviso de stock bajo)
- [ ] Ventas
- [ ] Clientes
- [ ] Compras y proveedores
- [ ] Finanzas
- [ ] Reportes
