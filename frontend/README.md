# Gestor — Frontend (Angular 18)

Angular 18 · TypeScript · CSS vanilla

## Instalación

```bash
cd frontend
npm install
```

## Desarrollo (con proxy al backend)

```bash
# El backend DEBE estar corriendo en http://127.0.0.1:5000
npm start
# o bien:
ng serve --proxy-config proxy.conf.json

# Abre http://localhost:4200
```

El archivo `proxy.conf.json` redirige todas las peticiones `/api/*`
al backend Flask, evitando problemas de CORS y cookies en desarrollo.

## Build de producción

```bash
npm run build
# Genera dist/frontend/browser/
```

Sirve los archivos de `dist/` con cualquier servidor estático
(Nginx, Apache, `serve`, etc.) y configura el backend con
`FRONTEND_ORIGIN=https://tudominio.com`.

## Estructura de componentes

```
src/app/
├── services/
│   └── api.service.ts        ← Todas las llamadas HTTP al backend
├── guards/
│   └── auth.guard.ts         ← authGuard / noAuthGuard / setupGuard
├── components/
│   ├── login/                ← Pantalla de inicio de sesión
│   ├── setup/                ← Configuración inicial (1 sola vez)
│   ├── layout/               ← Sidebar + header + router-outlet
│   ├── panel/                ← Dashboard con KPIs
│   └── modulo/               ← Placeholder "próximamente"
├── app.routes.ts             ← Definición de rutas
└── app.config.ts             ← Providers: router + HttpClient
```

## Flujo de navegación

```
/ → /panel
       ↓ authGuard
       ├── no tiene usuarios → /setup
       └── no autenticado   → /login

/setup  → setupGuard: si ya hay usuarios → /login
/login  → noAuthGuard: si ya autenticado → /panel
```
