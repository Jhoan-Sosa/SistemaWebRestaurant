import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, map } from 'rxjs';
import { ApiService } from './api.service';
import { ClaveRol, EstadoCuenta, RolCatalogo, UsuarioCuenta } from '../models/auth.models';

/**
 * Gestión de usuarios y roles (sólo Administrador).
 * Responsabilidad: llamar a /api/usuarios para aprobar cuentas asignando un
 * rol y para activarlas o desactivarlas.
 */
@Injectable({ providedIn: 'root' })
export class UsuariosService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  listar(estado?: EstadoCuenta): Observable<{ usuarios: UsuarioCuenta[]; yo: number }> {
    const params: Record<string, string> = estado ? { estado } : {};
    return this.http.get<{ usuarios: UsuarioCuenta[]; yo: number }>('/api/usuarios', { params, withCredentials: true });
  }

  roles(): Observable<RolCatalogo[]> {
    return this.http
      .get<{ roles: RolCatalogo[] }>('/api/usuarios/roles', { withCredentials: true })
      .pipe(map((r) => r.roles));
  }

  asignarRol(id: number, rol: ClaveRol): Observable<{ ok: boolean; usuario: UsuarioCuenta }> {
    return this.http.put<{ ok: boolean; usuario: UsuarioCuenta }>(
      `/api/usuarios/${id}/rol`, { rol }, { headers: this.api.csrfHeaders(), withCredentials: true });
  }

  cambiarEstado(id: number, estado: 'activo' | 'inactivo'): Observable<{ ok: boolean; usuario: UsuarioCuenta }> {
    return this.http.put<{ ok: boolean; usuario: UsuarioCuenta }>(
      `/api/usuarios/${id}/estado`, { estado }, { headers: this.api.csrfHeaders(), withCredentials: true });
  }
}
