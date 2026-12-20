import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import {
  Cliente, ClienteFormulario, HistorialCliente, NuevoPago, PagoCliente, SaldoCliente,
} from '../models/clientes.models';

/** RF-07: CRUD de clientes, historial de compras, saldo pendiente y abonos (backend: clientes_rutas.py). */
@Injectable({ providedIn: 'root' })
export class ClientesService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  private escritura() {
    return { headers: this.api.csrfHeaders(), withCredentials: true };
  }

  listar(filtro: { buscar?: string; inactivos?: boolean; con_saldo?: boolean } = {}): Observable<Cliente[]> {
    let params = new HttpParams();
    if (filtro.buscar)    params = params.set('buscar', filtro.buscar);
    if (filtro.inactivos) params = params.set('inactivos', '1');
    if (filtro.con_saldo) params = params.set('con_saldo', '1');
    return this.http.get<Cliente[]>('/api/clientes', { params, withCredentials: true });
  }

  obtener(id: number): Observable<Cliente> {
    return this.http.get<Cliente>(`/api/clientes/${id}`, { withCredentials: true });
  }

  crear(data: ClienteFormulario): Observable<{ ok: boolean; id: number }> {
    return this.http.post<{ ok: boolean; id: number }>('/api/clientes', data, this.escritura());
  }

  actualizar(id: number, data: Partial<ClienteFormulario>): Observable<{ ok: boolean; cliente: Cliente }> {
    return this.http.put<{ ok: boolean; cliente: Cliente }>(`/api/clientes/${id}`, data, this.escritura());
  }

  eliminar(id: number): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(`/api/clientes/${id}`, this.escritura());
  }

  reactivar(id: number): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(`/api/clientes/${id}/reactivar`, {}, this.escritura());
  }

  historial(id: number): Observable<HistorialCliente> {
    return this.http.get<HistorialCliente>(`/api/clientes/${id}/historial`, { withCredentials: true });
  }

  saldo(id: number): Observable<SaldoCliente> {
    return this.http.get<SaldoCliente>(`/api/clientes/${id}/saldo`, { withCredentials: true });
  }

  pagos(id: number): Observable<PagoCliente[]> {
    return this.http.get<PagoCliente[]>(`/api/clientes/${id}/pagos`, { withCredentials: true });
  }

  registrarPago(id: number, data: NuevoPago): Observable<{ ok: boolean; saldo_restante: number }> {
    return this.http.post<{ ok: boolean; saldo_restante: number }>(
      `/api/clientes/${id}/pagos`, data, this.escritura());
  }
}
