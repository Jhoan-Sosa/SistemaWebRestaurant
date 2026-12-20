# Gestor — Backend (API REST)

Flask 3.x · Python 3.11+ · PostgreSQL (Neon) vía `psycopg2`

## Instalación

```bash
cd backend
python -m pip install -r requirements.txt
```

Crea `backend/.env` con la cadena de conexión (no se sube a git):

```
DATABASE_URL=postgresql://usuario:clave@host/neondb?sslmode=require
DATABASE_URL_UNPOOLED=postgresql://usuario:clave@host/neondb?sslmode=require   # opcional, tiene prioridad
```

## Ejecución

```bash
python app.py
# Servidor en http://127.0.0.1:5000
```

Al arrancar se ejecutan, en orden, `init_db()`, `init_ventas()`, `init_productos()`,
`init_inventario()`, `init_compras()` e `init_clientes()`. Todas usan
`CREATE TABLE IF NOT EXISTS`: no borran ni alteran tablas ni datos existentes.

| Variable          | Por defecto              | Descripción                        |
|-------------------|--------------------------|------------------------------------|
| `PORT`            | `5000`                   | Puerto del servidor                |
| `FRONTEND_ORIGIN` | `http://localhost:4200`  | Origen Angular permitido por CORS  |

## Endpoints

Todos excepto `estado`, `setup` y `login` exigen sesión. POST/PUT/DELETE exigen la cabecera `X-CSRF-Token`.

### Autenticación y navegación
| Método | Ruta               | Descripción                            |
|--------|--------------------|----------------------------------------|
| GET    | `/api/estado`      | Estado del sistema + token CSRF        |
| POST   | `/api/setup`       | Crear primer usuario (sólo sin usuarios) |
| POST   | `/api/login`       | Iniciar sesión                         |
| POST   | `/api/logout`      | Cerrar sesión                          |
| GET    | `/api/panel`       | KPIs reales + módulos                  |
| GET    | `/api/modulo/:nom` | Placeholder de módulos no implementados (compras, finanzas, reportes, configuración) |

### Ventas (RF-05)
| Método | Ruta                       | Descripción |
|--------|----------------------------|-------------|
| GET    | `/api/ventas`              | Listar (`?estado=activa\|anulada`), incluye cliente |
| POST   | `/api/ventas`              | Registrar. Opcional: `cliente_id`, `condicion_pago` (`contado`/`credito`), `monto_inicial` |
| GET    | `/api/ventas/:id`          | Venta con detalle |
| POST   | `/api/ventas/:id/anular`   | Anular, revertir stock y recalcular saldo del cliente |

### Inventario y productos
| Método | Ruta                              | Descripción |
|--------|-----------------------------------|-------------|
| GET    | `/api/productos`                  | Listar (`?buscar=&categoria=&inactivos=1&stock_bajo=1`) |
| POST   | `/api/productos`                  | Crear `{nombre, precio_unitario, categoria, stock, codigo?, stock_minimo?}` |
| GET    | `/api/productos/:id`              | Obtener |
| PUT    | `/api/productos/:id`              | Editar (si cambia `stock` → ajuste en el kardex) |
| DELETE | `/api/productos/:id`              | Baja lógica |
| POST   | `/api/productos/:id/reactivar`    | Reactivar |
| GET/POST | `/api/categorias`               | Listar / crear categoría |
| DELETE | `/api/categorias/:id`             | Eliminar (si no tiene productos activos) |
| GET    | `/api/inventario/alertas`         | Productos con stock bajo (`?umbral=N` opcional) |
| GET/PUT | `/api/inventario/umbral`         | Umbral global de stock bajo `{umbral}` |
| GET    | `/api/inventario/movimientos`     | Kardex (`?producto_id=&tipo=&motivo=&limit=&offset=`) |
| POST   | `/api/inventario/movimientos`     | Entrada/salida manual `{producto_id, tipo, cantidad, motivo?, notas?}` |
| GET/POST | `/api/compras`                  | Listar / registrar compra (genera entradas automáticas) |
| GET    | `/api/compras/:id`                | Compra con detalle |

### Clientes (RF-07)
| Método | Ruta                              | Descripción |
|--------|-----------------------------------|-------------|
| GET    | `/api/clientes`                   | Listar con saldo (`?buscar=&con_saldo=1&inactivos=1`) |
| POST   | `/api/clientes`                   | Registrar `{nombre, telefono y/o email, tipo_documento?, numero_documento?, direccion?, notas?}` |
| GET    | `/api/clientes/:id`               | Datos + saldo + resumen |
| PUT    | `/api/clientes/:id`               | Editar |
| DELETE | `/api/clientes/:id`               | Baja lógica (sólo con saldo 0) |
| POST   | `/api/clientes/:id/reactivar`     | Reactivar |
| GET    | `/api/clientes/:id/historial`     | Historial de compras |
| GET    | `/api/clientes/:id/saldo`         | Saldo pendiente y ventas pendientes |
| GET/POST | `/api/clientes/:id/pagos`       | Listar / registrar abono `{monto, metodo_pago, venta_id?, notas?}` |

## Archivos por responsabilidad

| Archivo | Responsabilidad |
|---------|-----------------|
| `app.py`, `auth.py`, `db.py` | Arranque, seguridad (CSRF, sesión, rate limit), conexión por request (`flask.g`) |
| `serializacion_json.py` | Decimal/fecha → JSON (compartido) |
| `validaciones_comunes.py` | Validadores primitivos (número, entero, largo) |
| `rutas_utilidades.py` | Manejo uniforme de errores + rollback, lectura de `?query` |
| `panel_indicadores.py` | KPIs del panel |
| `ventas_*.py` | RF-05 (ver docstrings) |
| `productos_modelo.py` | Tablas `categorias`, `productos_stock_minimo` |
| `productos_validaciones.py` | Validación de nombre, precio, stock, categoría, código |
| `productos_registro.py` / `_consulta.py` / `_actualizacion.py` / `_eliminacion.py` | CRUD de productos |
| `productos_categorias.py` | Categorías |
| `productos_stock_minimo.py` | Umbral propio por producto |
| `inventario_modelo.py` | Tablas `movimientos_inventario`, `inventario_parametros` |
| `inventario_movimientos.py` | Único punto que modifica `productos.stock` + kardex |
| `inventario_alertas.py` | Detección de stock bajo y umbral global |
| `inventario_validaciones.py` | Validación de movimientos manuales y umbral |
| `inventario_rutas.py` | Endpoints de productos, categorías e inventario |
| `compras_modelo.py` / `_registro.py` / `_consulta.py` / `_validaciones.py` / `_rutas.py` | Compras con entrada automática |
| `clientes_modelo.py` | Tablas `clientes`, `ventas_clientes`, `pagos_clientes` |
| `clientes_validaciones.py` | Validación de datos de contacto y pagos |
| `clientes_registro.py` / `_consulta.py` / `_actualizacion.py` / `_eliminacion.py` | CRUD + historial de clientes |
| `clientes_saldo.py` | Cálculo de saldo pendiente y abonos |
| `clientes_ventas.py` | Integración venta ↔ cliente (RF-05 ↔ RF-07) |
| `clientes_rutas.py` | Endpoints de clientes |

## Flujo CSRF

1. Angular llama **GET /api/estado** → Flask crea sesión y devuelve `csrf_token`.
2. Angular almacena el token en memoria (`ApiService`).
3. En cada POST/PUT/DELETE Angular envía `X-CSRF-Token: <token>` en las cabeceras.
4. Flask verifica la cabecera contra el token guardado en la sesión.

## Base de datos

PostgreSQL en Neon (`DATABASE_URL`). La `secret_key` sigue en `backend/data/secret_key`
(carpeta `data/` en `.gitignore`).
