// Modelos de Compras y proveedores: proveedores, órdenes de compra y recepciones.
// Reflejan las respuestas JSON de proveedores_rutas.py y compras_rutas.py.
import { Compra } from './inventario.models';

export interface Proveedor {
  id: number;
  razon_social: string;
  ruc: string;
  contacto: string;
  telefono: string;
  email: string;
  direccion: string;
  dias_credito: number;
  notas: string;
  activo: boolean;
  saldo_por_pagar: number;
  ordenes_abiertas: number;
  resumen?: { compras: number; total_comprado: number; ultima_compra: string | null };
}

export interface ProveedorFormulario {
  razon_social: string;
  ruc: string;
  contacto: string;
  telefono: string;
  email: string;
  direccion: string;
  dias_credito: number;
  notas: string;
}

export function proveedorVacio(): ProveedorFormulario {
  return { razon_social: '', ruc: '', contacto: '', telefono: '', email: '', direccion: '', dias_credito: 0, notas: '' };
}

export type EstadoOrden = 'pendiente' | 'parcial' | 'recibida' | 'cancelada';
export type CondicionPago = 'contado' | 'credito';

export const ETIQUETAS_ESTADO_ORDEN: Record<EstadoOrden, string> = {
  pendiente: 'Pendiente', parcial: 'Recibida parcial', recibida: 'Recibida', cancelada: 'Cancelada',
};

export interface OrdenCompra {
  id: number;
  numero: string;
  fecha: string;
  fecha_entrega: string | null;
  estado: EstadoOrden;
  condicion_pago: CondicionPago;
  total: number;
  notas: string;
  proveedor_id: number;
  proveedor: string;
  usuario: string;
  cancelada_en: string | null;
  motivo_cancelacion: string;
  unidades: number;
  unidades_recibidas: number;
}

export interface DetalleOrden {
  id: number;
  producto_id: number;
  producto_codigo: string;
  producto_nombre: string;
  producto_activo: boolean;
  cantidad: number;
  cantidad_recibida: number;
  pendiente: number;
  costo_unitario: number;
  subtotal: number;
}

export interface OrdenCompraDetalle extends OrdenCompra {
  detalle: DetalleOrden[];
  recepciones: Compra[];
}

export interface ItemOrden { producto_id: number; cantidad: number; costo_unitario: number; }

export interface NuevaOrden {
  proveedor_id: number;
  fecha_entrega: string | null;
  condicion_pago: CondicionPago;
  notas: string;
  items: ItemOrden[];
}

export interface NuevaRecepcion {
  items: { producto_id: number; cantidad: number; costo_unitario?: number }[];
  metodo_pago?: string;
  fecha_vencimiento?: string | null;
  notas?: string;
}

export interface RespuestaRecepcion {
  ok: boolean;
  orden_numero: string;
  estado_orden: EstadoOrden;
  compra: { id: number; numero: string; total: number; condicion_pago: CondicionPago; fecha_vencimiento: string | null };
}

export interface HistorialProveedor {
  ordenes: Pick<OrdenCompra, 'id' | 'numero' | 'fecha' | 'fecha_entrega' | 'estado' | 'condicion_pago' | 'total'>[];
  compras: { id: number; numero: string; fecha: string; total: number; condicion_pago: CondicionPago;
             fecha_vencimiento: string | null; orden_numero: string | null }[];
}
