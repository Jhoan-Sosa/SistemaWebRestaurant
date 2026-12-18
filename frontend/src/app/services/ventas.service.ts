import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { ApiService } from './api.service';

// ---- Interfaces de dominio -------------------------------------------

export interface Producto {
  id: number;
  codigo: string;
  nombre: string;
  descripcion: string;
  precio_unitario: number;
  stock: number;
  categoria: string;
}

export interface ItemDetalle {
  id: number;
  producto_id: number;
  producto_nombre: string;
  producto_codigo: string;
  cantidad: number;
  precio_unitario: number;
  descuento_item: number;
  subtotal_item: number;
}

export interface Venta {
  id: number;
  numero: string;
  fecha: string;
  estado: 'activa' | 'anulada';
  subtotal: number;
  descuento: number;
  impuesto: number;
  total: number;
  metodo_pago: string;
  notas: string;
  cajero: string;
  detalle?: ItemDetalle[];
}

export interface NuevoProducto {
  codigo: string;
  nombre: string;
  descripcion?: string;
  precio_unitario: number;
  stock: number;
  categoria?: string;
}

export interface NuevaVenta {
  metodo_pago: string;
  descuento: number;
  notas: string;
  items: {
    producto_id: number;
    cantidad: number;
    precio_unitario: number;
    descuento_item: number;
  }[];
}

// ---- Servicio --------------------------------------------------------

@Injectable({ providedIn: 'root' })
export class VentasService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  getProductos(): Observable<Producto[]> {
    return this.http.get<Producto[]>('/api/productos', { withCredentials: true });
  }

  crearProducto(data: NuevoProducto): Observable<{ ok: boolean; id: number }> {
    return this.http.post<{ ok: boolean; id: number }>(
      '/api/productos', data,
      { headers: this.api.csrfHeaders(), withCredentials: true },
    );
  }

  getVentas(estado?: string): Observable<Venta[]> {
    const qs = estado ? `?estado=${estado}` : '';
    return this.http.get<Venta[]>(`/api/ventas${qs}`, { withCredentials: true });
  }

  getVenta(id: number): Observable<Venta> {
    return this.http.get<Venta>(`/api/ventas/${id}`, { withCredentials: true });
  }

  crearVenta(data: NuevaVenta): Observable<{ ok: boolean; venta: any }> {
    return this.http.post<{ ok: boolean; venta: any }>(
      '/api/ventas', data,
      { headers: this.api.csrfHeaders(), withCredentials: true },
    );
  }

  anularVenta(id: number): Observable<{ ok: boolean; estado: string }> {
    return this.http.post<{ ok: boolean; estado: string }>(
      `/api/ventas/${id}/anular`, {},
      { headers: this.api.csrfHeaders(), withCredentials: true },
    );
  }
}
