import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';
import { Categoria, ProductoFormulario, ProductoInventario } from '../models/inventario.models';

/** CRUD de productos y categorías (backend: inventario_rutas.py). */
@Injectable({ providedIn: 'root' })
export class ProductosService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  private escritura() {
    return { headers: this.api.csrfHeaders(), withCredentials: true };
  }

  listar(filtro: { buscar?: string; categoria?: string; inactivos?: boolean; stock_bajo?: boolean } = {}):
      Observable<ProductoInventario[]> {
    let params = new HttpParams();
    if (filtro.buscar)     params = params.set('buscar', filtro.buscar);
    if (filtro.categoria)  params = params.set('categoria', filtro.categoria);
    if (filtro.inactivos)  params = params.set('inactivos', '1');
    if (filtro.stock_bajo) params = params.set('stock_bajo', '1');
    return this.http.get<ProductoInventario[]>('/api/productos', { params, withCredentials: true });
  }

  obtener(id: number): Observable<ProductoInventario> {
    return this.http.get<ProductoInventario>(`/api/productos/${id}`, { withCredentials: true });
  }

  crear(data: ProductoFormulario): Observable<{ ok: boolean; id: number; codigo: string }> {
    return this.http.post<{ ok: boolean; id: number; codigo: string }>('/api/productos', data, this.escritura());
  }

  actualizar(id: number, data: Partial<ProductoFormulario>): Observable<{ ok: boolean; producto: ProductoInventario }> {
    return this.http.put<{ ok: boolean; producto: ProductoInventario }>(`/api/productos/${id}`, data, this.escritura());
  }

  eliminar(id: number): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(`/api/productos/${id}`, this.escritura());
  }

  reactivar(id: number): Observable<{ ok: boolean }> {
    return this.http.post<{ ok: boolean }>(`/api/productos/${id}/reactivar`, {}, this.escritura());
  }

  // ---- categorías ----

  listarCategorias(): Observable<Categoria[]> {
    return this.http.get<Categoria[]>('/api/categorias', { withCredentials: true });
  }

  crearCategoria(nombre: string, descripcion = ''): Observable<{ ok: boolean; categoria: Categoria }> {
    return this.http.post<{ ok: boolean; categoria: Categoria }>(
      '/api/categorias', { nombre, descripcion }, this.escritura());
  }

  eliminarCategoria(id: number): Observable<{ ok: boolean }> {
    return this.http.delete<{ ok: boolean }>(`/api/categorias/${id}`, this.escritura());
  }
}
