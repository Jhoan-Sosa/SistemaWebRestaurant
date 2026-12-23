import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpHeaders } from '@angular/common/http';
import { Observable, tap, of } from 'rxjs';

export interface EstadoResponse {
  tiene_usuarios: boolean;
  autenticado: boolean;
  nombre: string | null;
  rol?: string | null;
  rol_nombre?: string | null;
  csrf_token: string;
}

export interface LoginResponse {
  ok: boolean;
  nombre: string;
  rol?: string | null;
  rol_nombre?: string | null;
  csrf_token: string;
}

export interface SetupResponse {
  ok: boolean;
  mensaje: string;
}

export interface Modulo {
  clave: string;
  nombre: string;
  icono: string;
}

export interface PanelResponse {
  nombre: string;
  rol?: string | null;
  rol_nombre?: string | null;
  modulos: Modulo[];
  kpis: { ventas_hoy: number; productos: number; clientes: number; por_cobrar: number; por_pagar?: number; stock_bajo?: number };
}

export interface ModuloResponse {
  clave: string;
  titulo: string;
  disponible: boolean;
  mensaje: string;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  private csrfToken = '';

  // Caché simple para evitar llamadas redundantes
  private estadoCache: EstadoResponse | null = null;
  private cacheTs = 0;
  private readonly CACHE_TTL = 5000; // 5 segundos

  /** Headers con CSRF — usados internamente y por otros servicios (ej. VentasService). */
  csrfHeaders(): HttpHeaders {
    return new HttpHeaders({
      'Content-Type': 'application/json',
      'X-CSRF-Token': this.csrfToken,
    });
  }

  private headers(): HttpHeaders {
    return this.csrfHeaders();
  }

  /** Siempre llamar PRIMERO para obtener el token CSRF y el estado del sistema. */
  getEstado(force = false): Observable<EstadoResponse> {
    const ahora = Date.now();
    if (!force && this.estadoCache && ahora - this.cacheTs < this.CACHE_TTL) {
      return of(this.estadoCache);
    }
    return this.http
      .get<EstadoResponse>('/api/estado', { withCredentials: true })
      .pipe(
        tap((r) => {
          this.csrfToken = r.csrf_token;
          this.estadoCache = r;
          this.cacheTs = Date.now();
        })
      );
  }

  /** Invalida la caché (usar después de login/logout/setup). */
  invalidarCache(): void {
    this.estadoCache = null;
    this.cacheTs = 0;
  }

  setup(nombre: string, usuario: string, password: string, password2: string): Observable<SetupResponse> {
    return this.http.post<SetupResponse>(
      '/api/setup',
      { nombre, usuario, password, password2 },
      { headers: this.headers(), withCredentials: true }
    );
  }

  login(usuario: string, password: string, recordar: boolean): Observable<LoginResponse> {
    return this.http
      .post<LoginResponse>(
        '/api/login',
        { usuario, password, recordar },
        { headers: this.headers(), withCredentials: true }
      )
      .pipe(
        tap((r) => {
          this.csrfToken = r.csrf_token;
          this.invalidarCache();
        })
      );
  }

  logout(): Observable<{ ok: boolean; mensaje: string }> {
    return this.http
      .post<{ ok: boolean; mensaje: string }>(
        '/api/logout',
        {},
        { headers: this.headers(), withCredentials: true }
      )
      .pipe(tap(() => { this.csrfToken = ''; this.invalidarCache(); }));
  }

  getPanel(): Observable<PanelResponse> {
    return this.http.get<PanelResponse>('/api/panel', { withCredentials: true });
  }

  getModulo(nombre: string): Observable<ModuloResponse> {
    return this.http.get<ModuloResponse>(`/api/modulo/${nombre}`, { withCredentials: true });
  }
}
