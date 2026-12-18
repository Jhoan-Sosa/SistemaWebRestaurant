# Gestor — Backend (API REST)

Flask 3.x · Python 3.11+ · SQLite

## Instalación

```bash
cd backend
python -m pip install -r requirements.txt
```

## Ejecución

```bash
python app.py
# Servidor en http://127.0.0.1:5000
```

Variables de entorno opcionales:

| Variable          | Por defecto              | Descripción                        |
|-------------------|--------------------------|------------------------------------|
| `PORT`            | `5000`                   | Puerto del servidor                |
| `FRONTEND_ORIGIN` | `http://localhost:4200`  | Origen Angular permitido por CORS  |

## Endpoints

| Método | Ruta               | Auth | Descripción                            |
|--------|--------------------|------|----------------------------------------|
| GET    | `/api/estado`      | No   | Estado del sistema + token CSRF        |
| POST   | `/api/setup`       | No*  | Crear primer usuario administrador     |
| POST   | `/api/login`       | No   | Iniciar sesión                         |
| POST   | `/api/logout`      | Sí   | Cerrar sesión                          |
| GET    | `/api/panel`       | Sí   | Datos del panel (KPIs + módulos)       |
| GET    | `/api/modulo/:nom` | Sí   | Info de un módulo                      |

*Solo accesible si no hay usuarios registrados.

## Flujo CSRF

1. Angular llama **GET /api/estado** → Flask crea sesión y devuelve `csrf_token`.
2. Angular almacena el token en memoria (`ApiService`).
3. En cada POST/PUT/DELETE Angular envía `X-CSRF-Token: <token>` en las cabeceras.
4. Flask verifica la cabecera contra el token guardado en la sesión.

## Base de datos

- Archivo: `backend/data/erp.db` (SQLite, creado automáticamente)
- Tabla actual: `usuarios` (id, usuario, nombre, password_hash, creado_en, ultimo_acceso)
- Los datos son independientes del repositorio (carpeta `data/` en `.gitignore`)
