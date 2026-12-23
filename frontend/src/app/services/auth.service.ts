import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';
import { ApiService, EstadoResponse, LoginResponse } from './api.service';
import { RegistroDatos, RegistroRespuesta, RolCatalogo } from '../models/auth.models';

/**
 * Servicio de autenticación (login, registro, logout, estado y roles).
 *
 * Responsabilidad: punto único para las pantallas de acceso. Delega el estado,
 * el login y el logout en ApiService, que guarda el token CSRF que comparten
 * todos los servicios; así el flujo de login existente no cambia.
 */
@Injectable({ providedIn: 'root' })
export class AuthService {
  private api  = inject(ApiService);
  private http = inject(HttpClient);

  /** Obtiene el token CSRF y el estado de la sesión. Llamar antes de enviar formularios. */
  estado(force = false): Observable<EstadoResponse> {
    return this.api.getEstado(force);
  }

  login(usuario: string, password: string, recordar: boolean): Observable<LoginResponse> {
    return this.api.login(usuario, password, recordar);
  }

  logout(): Observable<{ ok: boolean; mensaje: string }> {
    return this.api.logout();
  }

  /** Roles que un usuario puede solicitar al registrarse (sin Administrador). */
  rolesSolicitables(): Observable<RolCatalogo[]> {
    return this.http
      .get<{ roles: RolCatalogo[] }>('/api/roles', { withCredentials: true })
      .pipe(map((r) => r.roles));
  }

  registro(datos: RegistroDatos): Observable<RegistroRespuesta> {
    return this.http.post<RegistroRespuesta>('/api/registro', datos, {
      headers: this.api.csrfHeaders(),
      withCredentials: true,
    });
  }
}
