import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import { Compra, NuevaCompra } from '../models/inventario.models';

/** Registro de compras: cada compra genera entradas automáticas de stock (backend: compras_rutas.py). */
@Injectable({ providedIn: 'root' })
export class ComprasService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  listar(): Observable<Compra[]> {
    return this.http.get<Compra[]>('/api/compras', { withCredentials: true });
  }

  crear(data: NuevaCompra): Observable<{ ok: boolean; compra: { id: number; numero: string; total: number } }> {
    return this.http.post<{ ok: boolean; compra: { id: number; numero: string; total: number } }>(
      '/api/compras', data, { headers: this.api.csrfHeaders(), withCredentials: true });
  }
}
