import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import {
  AlertasStock, FiltroMovimientos, MovimientoInventario, MovimientoManual,
} from '../models/inventario.models';

/** Alertas de stock bajo, umbral global y movimientos de inventario (backend: inventario_rutas.py). */
@Injectable({ providedIn: 'root' })
export class InventarioService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  alertas(umbral?: number | null): Observable<AlertasStock> {
    let params = new HttpParams();
    if (umbral !== undefined && umbral !== null) params = params.set('umbral', String(umbral));
    return this.http.get<AlertasStock>('/api/inventario/alertas', { params, withCredentials: true });
  }

  obtenerUmbral(): Observable<{ umbral: number }> {
    return this.http.get<{ umbral: number }>('/api/inventario/umbral', { withCredentials: true });
  }

  actualizarUmbral(umbral: number): Observable<{ ok: boolean; umbral: number }> {
    return this.http.put<{ ok: boolean; umbral: number }>(
      '/api/inventario/umbral', { umbral },
      { headers: this.api.csrfHeaders(), withCredentials: true });
  }

  movimientos(filtro: FiltroMovimientos = {}): Observable<MovimientoInventario[]> {
    let params = new HttpParams();
    if (filtro.producto_id) params = params.set('producto_id', String(filtro.producto_id));
    if (filtro.tipo)        params = params.set('tipo', filtro.tipo);
    if (filtro.motivo)      params = params.set('motivo', filtro.motivo);
    if (filtro.limit)       params = params.set('limit', String(filtro.limit));
    return this.http.get<MovimientoInventario[]>('/api/inventario/movimientos', { params, withCredentials: true });
  }

  registrarMovimiento(data: MovimientoManual): Observable<{ ok: boolean; stock: number }> {
    return this.http.post<{ ok: boolean; stock: number }>(
      '/api/inventario/movimientos', data,
      { headers: this.api.csrfHeaders(), withCredentials: true });
  }
}
