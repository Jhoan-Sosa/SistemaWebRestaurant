import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import { HistorialProveedor, Proveedor, ProveedorFormulario } from '../models/compras.models';

/** Gestión de proveedores: CRUD, baja lógica e historial (backend: proveedores_rutas.py). */
@Injectable({ providedIn: 'root' })
export class ProveedoresService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  private escritura() {
    return { headers: this.api.csrfHeaders(), withCredentials: true };
  }

  listar(filtro: { buscar?: string; inactivos?: boolean; con_saldo?: boolean } = {}): Observable<Proveedor[]> {
    let params = new HttpParams();
    if (filtro.buscar)    params = params.set('buscar', filtro.buscar);
    if (filtro.inactivos) params = params.set('inactivos', '1');
    if (filtro.con_saldo) params = params.set('con_saldo', '1');
    return this.http.get<Proveedor[]>('/api/proveedores', { params, withCredentials: true });
  }

  obtener(id: number): Observable<Proveedor> {
    return this.http.get<Proveedor>(`/api/proveedores/${id}`, { withCredentials: true });
  }

  crear(data: ProveedorFormulario): Observable<{ ok: boolean; id: number }> {
    return this.http.post<{ ok: boolean; id: number }>('/api/proveedores', data, this.escritura());
  }

  actualizar(id: number, data: Partial<ProveedorFormulario>): Observable<{ ok: boolean; proveedor: Proveedor }> {
    return this.http.put<{ ok: boolean; proveedor: Proveedor }>(`/api/proveedores/${id}`, data, this.escritura());
  }

  eliminar(id: number): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(`/api/proveedores/${id}`, this.escritura());
  }

  reactivar(id: number): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(`/api/proveedores/${id}/reactivar`, {}, this.escritura());
  }

  historial(id: number): Observable<HistorialProveedor> {
    return this.http.get<HistorialProveedor>(`/api/proveedores/${id}/historial`, { withCredentials: true });
  }
}
