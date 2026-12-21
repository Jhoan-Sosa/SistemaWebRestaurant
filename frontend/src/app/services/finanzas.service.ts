import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import {
  Balance, Caja, CuentasCobrar, CuentasPagar, NuevoMovimiento, OpcionesFinanzas, PagoProveedor,
  Periodo, ResumenCaja, ResumenFlujo, TipoMovimientoFinanciero,
} from '../models/finanzas.models';

/** RF-09 (backend: finanzas_rutas.py): ingresos/egresos, cuentas por cobrar/pagar, balance y caja diaria. */
@Injectable({ providedIn: 'root' })
export class FinanzasService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  private escritura() {
    return { headers: this.api.csrfHeaders(), withCredentials: true };
  }

  private periodo(p: Periodo, extra: Record<string, string | undefined> = {}): HttpParams {
    let params = new HttpParams().set('desde', p.desde).set('hasta', p.hasta);
    for (const [k, v] of Object.entries(extra)) if (v) params = params.set(k, v);
    return params;
  }

  opciones(): Observable<OpcionesFinanzas> {
    return this.http.get<OpcionesFinanzas>('/api/finanzas/opciones', { withCredentials: true });
  }

  flujo(tipo: TipoMovimientoFinanciero, p: Periodo, metodo?: string): Observable<ResumenFlujo> {
    return this.http.get<ResumenFlujo>(`/api/finanzas/${tipo}s`,
      { params: this.periodo(p, { metodo }), withCredentials: true });
  }

  registrar(tipo: TipoMovimientoFinanciero, data: NuevoMovimiento): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(`/api/finanzas/${tipo}s`, data, this.escritura());
  }

  anular(id: number, motivo: string): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(`/api/finanzas/movimientos/${id}/anular`, { motivo }, this.escritura());
  }

  cuentasCobrar(): Observable<CuentasCobrar> {
    return this.http.get<CuentasCobrar>('/api/finanzas/cuentas-cobrar', { withCredentials: true });
  }

  cuentasPagar(proveedorId?: number): Observable<CuentasPagar> {
    let params = new HttpParams();
    if (proveedorId) params = params.set('proveedor_id', proveedorId);
    return this.http.get<CuentasPagar>('/api/finanzas/cuentas-pagar', { params, withCredentials: true });
  }

  pagosProveedores(): Observable<PagoProveedor[]> {
    return this.http.get<PagoProveedor[]>('/api/finanzas/cuentas-pagar/pagos', { withCredentials: true });
  }

  pagarProveedor(data: { compra_id: number; monto: number; metodo_pago: string; notas?: string })
      : Observable<{ ok: boolean; numero: string; saldo_restante: number }> {
    return this.http.post<{ ok: boolean; numero: string; saldo_restante: number }>(
      '/api/finanzas/cuentas-pagar/pagos', data, this.escritura());
  }

  balance(p: Periodo): Observable<Balance> {
    return this.http.get<Balance>('/api/finanzas/balance', { params: this.periodo(p), withCredentials: true });
  }

  caja(fecha?: string): Observable<ResumenCaja> {
    const params = fecha ? new HttpParams().set('fecha', fecha) : new HttpParams();
    return this.http.get<ResumenCaja>('/api/finanzas/caja', { params, withCredentials: true });
  }

  historialCajas(): Observable<Caja[]> {
    return this.http.get<Caja[]>('/api/finanzas/caja/historial', { withCredentials: true });
  }

  abrirCaja(monto_apertura: number, notas = ''): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>('/api/finanzas/caja/abrir', { monto_apertura, notas }, this.escritura());
  }

  cerrarCaja(monto_contado: number, notas = '', fecha?: string)
      : Observable<{ ok: boolean; monto_esperado: number; monto_contado: number; diferencia: number }> {
    return this.http.post<{ ok: boolean; monto_esperado: number; monto_contado: number; diferencia: number }>(
      '/api/finanzas/caja/cerrar', { monto_contado, notas, fecha }, this.escritura());
  }
}
