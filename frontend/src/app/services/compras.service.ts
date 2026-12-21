import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import { Compra, NuevaCompra } from '../models/inventario.models';
import {
  NuevaOrden, NuevaRecepcion, OrdenCompra, OrdenCompraDetalle, RespuestaRecepcion,
} from '../models/compras.models';

type RespuestaCompra = { ok: boolean; compra: { id: number; numero: string; total: number } };
type RespuestaOrden  = { ok: boolean; orden: { id: number; numero: string; total: number } };

/**
 * Compras (backend: compras_rutas.py): compras directas, órdenes de compra y
 * recepción de mercancía. Cada compra/recepción genera entradas automáticas de stock.
 */
@Injectable({ providedIn: 'root' })
export class ComprasService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  private escritura() {
    return { headers: this.api.csrfHeaders(), withCredentials: true };
  }

  listar(filtro: { proveedor_id?: number; orden_id?: number; limit?: number } = {}): Observable<Compra[]> {
    let params = new HttpParams();
    if (filtro.proveedor_id) params = params.set('proveedor_id', filtro.proveedor_id);
    if (filtro.orden_id)     params = params.set('orden_id', filtro.orden_id);
    if (filtro.limit)        params = params.set('limit', filtro.limit);
    return this.http.get<Compra[]>('/api/compras', { params, withCredentials: true });
  }

  crear(data: NuevaCompra): Observable<RespuestaCompra> {
    return this.http.post<RespuestaCompra>('/api/compras', data, this.escritura());
  }

  // ---- órdenes de compra ----
  listarOrdenes(filtro: { estado?: string; proveedor_id?: number } = {}): Observable<OrdenCompra[]> {
    let params = new HttpParams();
    if (filtro.estado)       params = params.set('estado', filtro.estado);
    if (filtro.proveedor_id) params = params.set('proveedor_id', filtro.proveedor_id);
    return this.http.get<OrdenCompra[]>('/api/compras/ordenes', { params, withCredentials: true });
  }

  obtenerOrden(id: number): Observable<OrdenCompraDetalle> {
    return this.http.get<OrdenCompraDetalle>(`/api/compras/ordenes/${id}`, { withCredentials: true });
  }

  crearOrden(data: NuevaOrden): Observable<RespuestaOrden> {
    return this.http.post<RespuestaOrden>('/api/compras/ordenes', data, this.escritura());
  }

  actualizarOrden(id: number, data: NuevaOrden): Observable<RespuestaOrden> {
    return this.http.put<RespuestaOrden>(`/api/compras/ordenes/${id}`, data, this.escritura());
  }

  cancelarOrden(id: number, motivo: string): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(`/api/compras/ordenes/${id}/cancelar`, { motivo }, this.escritura());
  }

  recibir(id: number, data: NuevaRecepcion): Observable<RespuestaRecepcion> {
    return this.http.post<RespuestaRecepcion>(`/api/compras/ordenes/${id}/recepciones`, data, this.escritura());
  }
}
