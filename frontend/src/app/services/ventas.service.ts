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
  cliente_id?: number | null;        // RF-07
  cliente_nombre?: string | null;
  condicion_pago?: 'contado' | 'credito' | null;
  detalle?: ItemDetalle[];
}

export interface NuevaVenta {
  metodo_pago: string;
  descuento: number;
  notas: string;
  cliente_id?: number | null;                 // RF-07 (opcional)
  condicion_pago?: 'contado' | 'credito';
  monto_inicial?: number;
  items: {
    producto_id: number;
    cantidad: number;
    precio_unitario: number;
    descuento_item: number;
  }[];
}

export interface RespuestaAnulacion {
  ok: boolean;
  estado: string;
  cliente: { cliente_nombre: string; condicion_pago: string; pagos_a_devolver: number | null } | null;
}

// ---- Servicio --------------------------------------------------------

@Injectable({ providedIn: 'root' })
export class VentasService {
  private http = inject(HttpClient);
  private api  = inject(ApiService);

  getProductos(): Observable<Producto[]> {
    return this.http.get<Producto[]>('/api/productos', { withCredentials: true });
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

  anularVenta(id: number): Observable<RespuestaAnulacion> {
    return this.http.post<RespuestaAnulacion>(
      `/api/ventas/${id}/anular`, {},
      { headers: this.api.csrfHeaders(), withCredentials: true },
    );
  }
}
