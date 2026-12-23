import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { map, catchError, of } from 'rxjs';
import { ApiService } from '../services/api.service';

/** Rutas que requieren estar autenticado (panel, módulos). */
export const authGuard: CanActivateFn = () => {
  const api    = inject(ApiService);
  const router = inject(Router);

  return api.getEstado().pipe(
    map((estado) => {
      if (!estado.tiene_usuarios) return router.createUrlTree(['/setup']);
      if (!estado.autenticado)    return router.createUrlTree(['/login']);
      return true;
    }),
    catchError(() => of(router.createUrlTree(['/login'])))
  );
};

/** Rutas que requieren NO estar autenticado (login). */
export const noAuthGuard: CanActivateFn = () => {
  const api    = inject(ApiService);
  const router = inject(Router);

  return api.getEstado().pipe(
    map((estado) => {
      if (!estado.tiene_usuarios) return router.createUrlTree(['/setup']);
      if (estado.autenticado)     return router.createUrlTree(['/panel']);
      return true;
    }),
    catchError(() => of(true))
  );
};

/**
 * Rutas exclusivas del Administrador (Usuarios y roles). Usa el rol guardado
 * en la sesión al iniciar sesión; el backend vuelve a comprobarlo en la BD.
 */
export const adminGuard: CanActivateFn = () => {
  const api    = inject(ApiService);
  const router = inject(Router);

  return api.getEstado().pipe(
    map((estado) => estado.rol === 'administrador' ? true : router.createUrlTree(['/panel'])),
    catchError(() => of(router.createUrlTree(['/panel'])))
  );
};

/** Ruta /setup: solo accesible si NO hay usuarios registrados. */
export const setupGuard: CanActivateFn = () => {
  const api    = inject(ApiService);
  const router = inject(Router);

  return api.getEstado().pipe(
    map((estado) => {
      if (estado.tiene_usuarios) return router.createUrlTree(['/login']);
      return true;
    }),
    catchError(() => of(true))
  );
};
