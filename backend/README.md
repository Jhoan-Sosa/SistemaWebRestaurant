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
`init_inventario()`, `init_proveedores()`, `init_compras()`, `init_clientes()` e
`init_finanzas()`. Todas usan `CREATE TABLE IF NOT EXISTS`: no borran ni alteran
tablas ni datos existentes.

| Variable          | Por defecto              | Descripción                        |
|-------------------|--------------------------|------------------------------------|
| `PORT`            | `5000`                   | Puerto del servidor                |
| `FRONTEND_ORIGIN` | `http://localhost:4200`  | Origen Angular permitido por CORS  |
| `ZONA_HORARIA`    | `America/Lima`           | Zona del negocio para agrupar por día (caja, balance, reportes) |
| `ZONA_HORARIA_RESPALDO` | `<-05>5`           | Se usa si PostgreSQL no reconoce `ZONA_HORARIA` (UTC−5 fijo) |

La exportación de reportes usa `openpyxl` (Excel) y `fpdf2` (PDF), incluidas en `requirements.txt`.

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
| GET    | `/api/modulo/:nom` | Placeholder de módulos no implementados (configuración) |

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

## Archivos por responsabilidad

| Archivo | Responsabilidad |
|---------|-----------------|
| `app.py`, `auth.py`, `db.py` | Arranque, seguridad (CSRF, sesión, rate limit), conexión por request (`flask.g`) |
| `serializacion_json.py` | Decimal/fecha → JSON (compartido) |
| `validaciones_comunes.py` | Validadores primitivos (número, entero, largo, contacto, RUC, fecha) |
| `fechas_periodo.py` | Zona horaria del negocio, día local y lectura de `?desde=&hasta=` |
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
| `proveedores_modelo.py` | Tabla `proveedores` |
| `proveedores_validaciones.py` | Validación de razón social, RUC, contacto, días de crédito |
| `proveedores_registro.py` | Alta y edición de proveedores |
| `proveedores_consulta.py` | Listado, ficha con saldo e historial |
| `proveedores_eliminacion.py` | Baja lógica (sin deuda ni órdenes abiertas) y reactivación |
| `proveedores_compras.py` | Vínculo compra ↔ proveedor/orden y condición de pago (→ cuentas por pagar) |
| `proveedores_rutas.py` | Endpoints de proveedores |
| `compras_modelo.py` | Tablas `ordenes_compra`, `detalle_ordenes_compra`, `recepciones_compra` (+ `compras`, `detalle_compras`) |
| `compras_validaciones.py` | Validación de compras directas, órdenes y recepciones |
| `compras_actualizacion_inventario.py` | Único punto que convierte una compra en stock (reusa el kardex) |
| `compras_registro.py` | Compra directa (sin orden) |
| `compras_orden.py` | Emitir, editar y cancelar órdenes de compra |
| `compras_recepcion.py` | Recepción total/parcial de mercancía de una orden |
| `compras_consulta.py` | Listado/detalle de compras y órdenes |
| `compras_rutas.py` | Endpoints de compras, órdenes y recepciones |
| `clientes_modelo.py` | Tablas `clientes`, `ventas_clientes`, `pagos_clientes` |
| `clientes_validaciones.py` | Validación de datos de contacto y pagos |
| `clientes_registro.py` / `_consulta.py` / `_actualizacion.py` / `_eliminacion.py` | CRUD + historial de clientes |
| `clientes_saldo.py` | Cálculo de saldo pendiente y abonos |
| `clientes_ventas.py` | Integración venta ↔ cliente (RF-05 ↔ RF-07) |
| `clientes_rutas.py` | Endpoints de clientes |
| `finanzas_modelo.py` | Tablas `pagos_proveedores`, `movimientos_financieros`, `cajas_diarias` |
| `finanzas_validaciones.py` | Validación de movimientos, pagos y caja |
| `finanzas_movimientos.py` | Motor común de flujos (consulta/agrupación) y movimientos manuales |
| `finanzas_ingresos.py` / `finanzas_egresos.py` | Fuentes de ingresos (ventas, cobros, manuales) y egresos (compras, pagos, manuales) |
| `finanzas_cuentas_cobrar.py` | Ventas a crédito pendientes con antigüedad |
| `finanzas_cuentas_pagar.py` | Saldos con proveedores y pagos |
| `finanzas_balance.py` | Balance del período y serie diaria |
| `finanzas_caja_diaria.py` | Apertura, arqueo y cierre de caja |
| `finanzas_caja_bloqueo.py` | Regla: sin movimientos en efectivo en una caja cerrada |
| `finanzas_rutas.py` | Endpoints de finanzas |
| `reportes_formato.py` | Estructura común de reportes (resumen + tablas) |
| `reportes_ventas_periodo.py` / `reportes_productos_mas_vendidos.py` / `reportes_ingresos_vs_egresos.py` / `reportes_estado_inventario.py` | Generadores de cada reporte |
| `reportes_exportacion_pdf.py` / `reportes_exportacion_excel.py` | Exportación a PDF (fpdf2) y Excel (openpyxl) |
| `reportes_rutas.py` | Catálogo y generación/descarga de reportes |

## Flujo CSRF

1. Angular llama **GET /api/estado** → Flask crea sesión y devuelve `csrf_token`.
2. Angular almacena el token en memoria (`ApiService`).
3. En cada POST/PUT/DELETE Angular envía `X-CSRF-Token: <token>` en las cabeceras.
4. Flask verifica la cabecera contra el token guardado en la sesión.

## Base de datos

PostgreSQL en Neon (`DATABASE_URL`). La `secret_key` sigue en `backend/data/secret_key`
(carpeta `data/` en `.gitignore`).
