# Gestor — Backend (API REST)

Flask 3.x · Python 3.11+ · PostgreSQL (Neon) vía `psycopg2`

## Instalación

```bash
cd backend
python -m pip install -r requirements.txt
```

Copia `backend/.env.example` como `backend/.env` y completa la cadena de conexión
(`backend/.env` no se sube a git):

```
DATABASE_URL=postgresql://usuario:clave@host/neondb?sslmode=require
DATABASE_URL_UNPOOLED=postgresql://usuario:clave@host/neondb?sslmode=require   # opcional, tiene prioridad
```

## Ejecución

```bash
cd backend
python app.py            # lanzador mínimo: importa la app de src/main.py
# o bien: python -m src.main
# Servidor en http://127.0.0.1:5000
```

El punto de entrada único es `src/main.py`. Al arrancar, `init_db()` ejecuta en orden
`init_usuarios()`, `migrar_usuarios()`, `init_ventas()`, `init_productos()`,
`init_inventario()`, `init_proveedores()`, `init_compras()`, `init_clientes()` e
`init_finanzas()` (cada una en su `src/repository/*_repository.py`). Todas usan
`CREATE TABLE IF NOT EXISTS` o comprueban antes de alterar: no borran tablas ni datos.

| Variable          | Por defecto              | Descripción                        |
|-------------------|--------------------------|------------------------------------|
| `PORT`            | `5000`                   | Puerto del servidor                |
| `FRONTEND_ORIGIN` | `http://localhost:4200`  | Origen Angular permitido por CORS  |
| `ZONA_HORARIA`    | `America/Lima`           | Zona del negocio para agrupar por día (caja, balance, reportes) |
| `ZONA_HORARIA_RESPALDO` | `<-05>5`           | Se usa si PostgreSQL no reconoce `ZONA_HORARIA` (UTC−5 fijo) |

La exportación de reportes usa `openpyxl` (Excel) y `fpdf2` (PDF), incluidas en `requirements.txt`.

## Endpoints

Todos excepto `estado`, `setup`, `login`, `registro` y `roles` exigen sesión. POST/PUT/DELETE exigen la cabecera `X-CSRF-Token`.

### Autenticación y navegación (`apis/auth_api.py`, `apis/panel_api.py`)
| Método | Ruta               | Descripción                            |
|--------|--------------------|----------------------------------------|
| GET    | `/api/estado`      | Estado del sistema + token CSRF + rol de la sesión |
| POST   | `/api/setup`       | Crear primer usuario (sólo sin usuarios) → Administrador |
| POST   | `/api/login`       | Iniciar sesión (403 `CUENTA_PENDIENTE` / `CUENTA_INACTIVA`) |
| POST   | `/api/registro`    | Crear cuenta `{nombre, usuario, email, password, password2, rol_solicitado?}` → 201; 422/409 con `campos` |
| GET    | `/api/roles`       | Roles que se pueden solicitar al registrarse |
| POST   | `/api/logout`      | Cerrar sesión                          |
| GET    | `/api/panel`       | KPIs reales + módulos + rol            |
| GET    | `/api/modulo/:nom` | Placeholder de módulos no implementados (configuración) |

### Usuarios y roles — sólo Administrador (`apis/usuarios_api.py`)
| Método | Ruta                          | Descripción |
|--------|-------------------------------|-------------|
| GET    | `/api/usuarios`               | Listar cuentas (pendientes primero) |
| GET    | `/api/usuarios/roles`         | Catálogo completo de roles |
| PUT    | `/api/usuarios/:id/rol`       | `{rol}` asigna el rol y activa la cuenta |
| PUT    | `/api/usuarios/:id/estado`    | `{estado: activo\|inactivo}` |

**Reglas de rol** (`services/usuarios_service.py`): la primera cuenta (setup o primer registro) es
Administrador activo; las cuentas creadas después quedan `pendiente` y sin rol hasta
que un Administrador les asigna uno (gerente, cajero, almacenista, contador o
administrador). Nadie puede cambiar su propio rol o estado. La migración
`usuarios_repository.migrar_usuarios()` añade `rol`, `rol_solicitado`, `estado` y `email`
a `usuarios`; las cuentas que ya existían quedan como Administrador activo.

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
| GET/POST | `/api/compras`                  | Listar / registrar compra directa (genera entradas automáticas) |
| GET    | `/api/compras/:id`                | Compra con detalle |

### Compras y proveedores
| Método | Ruta                                   | Descripción |
|--------|----------------------------------------|-------------|
| GET    | `/api/proveedores`                     | Listar con saldo por pagar (`?buscar=&con_saldo=1&inactivos=1`) |
| POST   | `/api/proveedores`                     | Registrar `{razon_social, telefono y/o email, ruc?, contacto?, direccion?, dias_credito?, notas?}` |
| GET/PUT | `/api/proveedores/:id`                | Ficha (saldo, resumen) / editar |
| DELETE | `/api/proveedores/:id`                 | Baja lógica (sin deuda ni órdenes abiertas) |
| POST   | `/api/proveedores/:id/reactivar`       | Reactivar |
| GET    | `/api/proveedores/:id/historial`       | Órdenes y compras del proveedor |
| POST   | `/api/compras`                         | Compra directa; opcional `proveedor_id`, `condicion_pago`, `metodo_pago`, `fecha_vencimiento` |
| GET    | `/api/compras/ordenes`                 | Listar (`?estado=pendiente\|parcial\|recibida\|cancelada\|abiertas&proveedor_id=`) |
| POST   | `/api/compras/ordenes`                 | Emitir `{proveedor_id, condicion_pago?, fecha_entrega?, notas?, items:[{producto_id, cantidad, costo_unitario}]}` |
| GET/PUT | `/api/compras/ordenes/:id`            | Orden con avance y recepciones / editar (sólo pendiente) |
| POST   | `/api/compras/ordenes/:id/cancelar`    | Cancelar `{motivo}` |
| POST   | `/api/compras/ordenes/:id/recepciones` | **Recepción de mercancía** → entrada automática de stock `{items:[{producto_id, cantidad, costo_unitario?}], metodo_pago?, fecha_vencimiento?, notas?}` |

### Finanzas (RF-09)
| Método | Ruta                                   | Descripción |
|--------|----------------------------------------|-------------|
| GET    | `/api/finanzas/opciones`               | Categorías, orígenes y métodos de pago |
| GET/POST | `/api/finanzas/ingresos`             | Ingresos del período (`?desde=&hasta=&metodo=`) / registrar ingreso manual |
| GET/POST | `/api/finanzas/egresos`              | Egresos del período / registrar egreso manual `{categoria, concepto, monto, metodo_pago, fecha?, notas?}` |
| POST   | `/api/finanzas/movimientos/:id/anular` | Anular ingreso/egreso manual `{motivo}` |
| GET    | `/api/finanzas/cuentas-cobrar`         | Ventas a crédito pendientes con antigüedad (cobros: `POST /api/clientes/:id/pagos`) |
| GET    | `/api/finanzas/cuentas-pagar`          | Compras a crédito pendientes con vencimiento |
| GET/POST | `/api/finanzas/cuentas-pagar/pagos`  | Pagos a proveedores / registrar `{compra_id, monto, metodo_pago, notas?}` |
| GET    | `/api/finanzas/balance`                | Balance del período (flujo, devengado, saldos) |
| GET    | `/api/finanzas/caja`                   | Caja del día (`?fecha=`): apertura + ingresos − egresos en efectivo |
| GET    | `/api/finanzas/caja/historial`         | Cajas anteriores |
| POST   | `/api/finanzas/caja/abrir` / `cerrar`  | `{monto_apertura}` / `{monto_contado, fecha?}` (arqueo con diferencia) |

### Reportes (RF-10)
| Método | Ruta                    | Descripción |
|--------|-------------------------|-------------|
| GET    | `/api/reportes`         | Catálogo |
| GET    | `/api/reportes/:tipo`   | `tipo` = `ventas` (`&agrupar=dia\|semana\|mes`), `productos-mas-vendidos` (`&limite=`), `ingresos-egresos`, `inventario`. `?desde=&hasta=&formato=json\|pdf\|excel` |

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

## Estructura por capas

Patrón de HaruNikkeiApp_Backend adaptado a Flask: **API → service → repository**.

- **apis/**: blueprints HTTP. Leen la petición, validan con `schemas/` y llaman a
  `services/`. Nunca consultan la BD.
- **services/**: reglas de negocio. Abren la transacción (`transaccion()`) y llaman
  a `repository/`.
- **repository/**: el único lugar que ejecuta SQL. `base_repository.py` es el único
  módulo que conoce el driver `psycopg2`.
- **schemas/**: validación de entradas y catálogos de valores. Sin acceso a la BD.
- **security/**: sesión requerida, roles, CSRF, rate limiting y traducción de errores.

Los errores de negocio se lanzan como `ValueError` (→ 422) o `LookupError` (→ 404).
`security/errors.responder()` los convierte en respuesta JSON; cualquier otra
excepción devuelve 500 y queda en el log. `transaccion()` hace COMMIT si el bloque
termina bien y ROLLBACK ante cualquier excepción.

```
backend/
  app.py                 Lanzador mínimo (python app.py / iniciar.bat)
  .env.example           Variables de entorno de ejemplo
  data/secret_key        Clave de sesión (se genera sola; no se versiona)
  src/
    main.py              App Flask: configuración, CORS, CSRF, teardown, blueprints, init_db()
    apis/                Blueprints HTTP
    services/            Lógica de negocio
    repository/          SQL (PostgreSQL)
    schemas/             Validación y catálogos
    security/            Acceso, CSRF, rate limiting, errores
```

## Archivos por responsabilidad

### Entrada y seguridad
| Archivo | Responsabilidad | Origen |
|---------|-----------------|--------|
| `app.py` | Lanzador: `from src.main import app, run` | antes contenía toda la app |
| `src/main.py` | Crea la app y aplica la configuración: sesión HttpOnly/SameSite=Lax de 8 h, `secret_key` y CORS. Registra `verificar_csrf` en `before_request`, `cerrar_conexion` en `teardown_appcontext` y los 11 blueprints, y ejecuta `init_db()` | `app.py` |
| `src/security/dependencies.py` | `login_requerido` (401) y `rol_requerido(*roles)` (403; lee el rol de la BD en cada petición) | `auth.py`, `auth_roles.py` |
| `src/security/csrf.py` | `get_csrf_token`, `verificar_csrf` | `auth_seguridad.py`, `app.py` |
| `src/security/rate_limit.py` | Login: 5 fallos en 5 min por IP. Registro: 10 solicitudes en 15 min por IP | `auth_seguridad.py` |
| `src/security/errors.py` | `responder()`: ValueError→422, LookupError→404, otra→500 | `rutas_utilidades.py` |

### APIs (`src/apis/`)
| Archivo | Rutas | Origen |
|---------|-------|--------|
| `api_utilidades.py` | Lectura segura de `?query`, cuerpo JSON y período `?desde=&hasta=` | `rutas_utilidades.py` |
| `auth_api.py` | `/api/estado`, `/api/setup`, `/api/login`, `/api/registro`, `/api/roles`, `/api/logout` | `auth_rutas.py` |
| `usuarios_api.py` | `/api/usuarios*` (sólo Administrador) | `usuarios_rutas.py` |
| `panel_api.py` | `/api/panel`, `/api/modulo/<nombre>` | `app.py` |
| `ventas_api.py` | `/api/ventas*` | `ventas_rutas.py` |
| `productos_api.py` | `/api/productos*`, `/api/categorias*` | `inventario_rutas.py` |
| `inventario_api.py` | `/api/inventario/*` | `inventario_rutas.py` |
| `clientes_api.py` | `/api/clientes*` | `clientes_rutas.py` |
| `proveedores_api.py` | `/api/proveedores*` | `proveedores_rutas.py` |
| `compras_api.py` | `/api/compras*` (compras, órdenes, recepciones) | `compras_rutas.py` |
| `finanzas_api.py` | `/api/finanzas/*` | `finanzas_rutas.py` |
| `reportes_api.py` | `/api/reportes*` (JSON, PDF, Excel) | `reportes_rutas.py` |

### Servicios (`src/services/`)
| Archivo | Responsabilidad | Origen |
|---------|-----------------|--------|
| `usuarios_service.py` | Setup, verificación de credenciales y registro (advisory lock, scrypt, regla del primer administrador). Asignación de rol y cambio de estado | `auth_registro.py`, `auth_roles.py`, `auth_rutas.py` |
| `panel_service.py` | KPIs del panel y módulos visibles según el rol | `panel_indicadores.py`, `app.py` |
| `ventas_service.py` | Cálculos, validación de stock, registro y anulación de ventas | `ventas_*.py` |
| `productos_service.py` | CRUD de productos, categorías y stock mínimo | `productos_*.py` |
| `inventario_service.py` | Único punto que modifica `productos.stock` (kardex). Alertas y umbral | `inventario_*.py` |
| `clientes_service.py` | CRUD de clientes, saldo, abonos y vínculo venta↔cliente | `clientes_*.py` |
| `proveedores_service.py` | CRUD de proveedores, saldo e historial | `proveedores_*.py` |
| `compras_service.py` | Compras directas, órdenes y recepción (total o parcial) con entrada de stock | `compras_*.py` |
| `finanzas_service.py` | Ingresos, egresos, cuentas por cobrar y por pagar, balance, caja diaria y su bloqueo | `finanzas_*.py` |
| `periodo_service.py` | Día local y resolución del período consultado | `fechas_periodo.py` |
| `reportes_service.py` | Generación de los 4 reportes y elección del exportador | `reportes_*.py` |
| `exportacion_pdf_service.py` / `exportacion_excel_service.py` | Exportación a PDF (fpdf2) y Excel (openpyxl) | `reportes_exportacion_*.py` |

### Repositorios (`src/repository/`)
| Archivo | Tablas / responsabilidad | Origen |
|---------|--------------------------|--------|
| `base_repository.py` | Conexión por petición en `flask.g`, `cerrar_conexion`, `nueva_conexion` (DDL), `cursor()`, `transaccion()`, `ErrorDuplicado` y conversión de filas a JSON | `db.py`, `serializacion_json.py` |
| `usuarios_repository.py` | `usuarios`: creación, migración de roles, consultas y escrituras | `app.init_db`, `auth_modelo.py`, `auth_*` |
| `panel_repository.py` | Conteos de los KPIs propios del panel | `panel_indicadores.py` |
| `ventas_repository.py` | `ventas`, `detalle_ventas` | `ventas_modelo.py` y otros |
| `productos_repository.py` | `productos`, `categorias`, `productos_stock_minimo` | `productos_*.py` |
| `inventario_repository.py` | `movimientos_inventario`, `inventario_parametros` | `inventario_*.py` |
| `clientes_repository.py` | `clientes`, `ventas_clientes`, `pagos_clientes` | `clientes_*.py` |
| `proveedores_repository.py` | `proveedores` | `proveedores_*.py` |
| `compras_repository.py` | `compras`, `detalle_compras`, `ordenes_compra`, `detalle_ordenes_compra`, `recepciones_compra` | `compras_*.py` |
| `finanzas_repository.py` | `pagos_proveedores`, `movimientos_financieros`, `cajas_diarias`, flujos y saldos | `finanzas_*.py` |
| `fechas_repository.py` | Zona horaria del negocio y fecha local en SQL | `fechas_periodo.py` |
| `reportes_repository.py` | Consultas agregadas de los reportes | `reportes_*.py` |

### Schemas (`src/schemas/`)
| Archivo | Responsabilidad | Origen |
|---------|-----------------|--------|
| `comun_schema.py` | Validadores primitivos: número, entero, largo, contacto, RUC, fecha | `validaciones_comunes.py` |
| `usuario_schema.py` | Roles y estados de cuenta. Validación de setup, login y registro | `auth_roles.py`, `auth_validaciones_registro.py` |
| `panel_schema.py` | Catálogo de módulos de navegación | `app.py` |
| `venta_schema.py` | Métodos y condiciones de pago, validación de ventas y del cliente de una venta | `ventas_*.py`, `clientes_ventas.py` |
| `producto_schema.py`, `inventario_schema.py`, `cliente_schema.py`, `proveedor_schema.py`, `compra_schema.py`, `finanzas_schema.py` | Validaciones y catálogos de cada dominio | `*_validaciones.py` |
| `periodo_schema.py` | Validación de `?desde=&hasta=` (máximo 3 años) | `fechas_periodo.py` |
| `reporte_schema.py` | Estructura común de reportes, formatos y catálogo | `reportes_formato.py` |

## Guía de ejecución y prueba

1. **Instalar dependencias:** `cd backend && python -m pip install -r requirements.txt`.
2. **Configurar:** copia `.env.example` como `.env` y rellena `DATABASE_URL`.
3. **Arrancar el backend:** `python app.py`. Debe responder en http://127.0.0.1:5000/api/estado
   con `{"tiene_usuarios": …, "csrf_token": …}`.
4. **Arrancar el frontend:** `cd frontend && npm start`. Se abre en http://localhost:4200,
   que debe coincidir con `FRONTEND_ORIGIN`.
5. **Prueba manual mínima:**
   1. Setup del primer usuario (o login si ya existe).
   2. El panel muestra los KPIs.
   3. Crea un producto y registra una entrada de inventario.
   4. Registra un cliente, un proveedor y una compra.
   5. Registra una venta a crédito y un abono del cliente.
   6. Abre la caja, registra un egreso y cierra la caja.
   7. Descarga un reporte en PDF y otro en Excel.
   8. Registra una cuenta desde «Crear cuenta» y apruébala desde «Usuarios y roles».
   9. Abre Configuración: debe mostrar «próximamente».
6. **Comprobaciones de seguridad:**
   - Un POST sin la cabecera `X-CSRF-Token` devuelve 400.
   - Las rutas protegidas sin sesión devuelven 401.
   - Seis logins fallidos seguidos devuelven 429.
   - La cookie `session` es HttpOnly y SameSite=Lax.

La refactorización se verificó con un escenario automático. Recorrió todos los
endpoints (auth, usuarios, panel, productos, inventario, clientes, proveedores,
compras, ventas, finanzas y reportes JSON/PDF/Excel) contra el backend anterior y
contra el nuevo, sobre un PostgreSQL local vacío. Las respuestas y el estado final
de la BD coincidieron.

## Flujo CSRF

1. Angular llama **GET /api/estado** → Flask crea sesión y devuelve `csrf_token`.
2. Angular almacena el token en memoria (`ApiService`).
3. En cada POST/PUT/DELETE Angular envía `X-CSRF-Token: <token>` en las cabeceras.
4. Flask verifica la cabecera contra el token guardado en la sesión.

## Base de datos

PostgreSQL en Neon (`DATABASE_URL`). La `secret_key` sigue en `backend/data/secret_key`
(carpeta `data/` en `.gitignore`).
