// Modelos de dominio de RF-07: Gestión de clientes.
// Reflejan las respuestas JSON de clientes_rutas.py.

export type TipoDocumento = 'NINGUNO' | 'DNI' | 'RUC' | 'CE' | 'PASAPORTE';
export type CondicionPago = 'contado' | 'credito';

export interface Cliente {
  id: number;
  nombre: string;
  tipo_documento: TipoDocumento;
  numero_documento: string;
  telefono: string;
  email: string;
  direccion: string;
  notas: string;
  activo: boolean;
  saldo_pendiente: number;
  compras: number;
  creado_en: string;
  resumen?: ResumenHistorial;
}

export interface ClienteFormulario {
  nombre: string;
  tipo_documento: TipoDocumento;
  numero_documento: string;
  telefono: string;
  email: string;
  direccion: string;
  notas: string;
}

export interface ResumenHistorial {
  compras: number;
  total_comprado: number;
  ultima_compra: string | null;
}

export interface CompraCliente {
  id: number;
  numero: string;
  fecha: string;
  estado: 'activa' | 'anulada';
  total: number;
  metodo_pago: string;
  condicion_pago: CondicionPago;
  pagado: number;
  saldo: number;
  unidades: number;
  cajero: string;
}

export interface HistorialCliente {
  resumen: ResumenHistorial;
  ventas: CompraCliente[];
}

export interface VentaPendiente {
  venta_id: number;
  numero: string;
  fecha: string;
  total: number;
  pagado: number;
  saldo: number;
}

export interface SaldoCliente {
  cliente_id: number;
  saldo_pendiente: number;
  ventas_pendientes: VentaPendiente[];
}

export interface PagoCliente {
  id: number;
  venta_id: number;
  venta_numero: string;
  venta_estado: string;
  monto: number;
  metodo_pago: string;
  tipo: 'inicial' | 'abono';
  notas: string;
  fecha: string;
  usuario: string | null;
}

export interface NuevoPago {
  monto: number;
  metodo_pago: string;
  venta_id?: number | null;
  notas?: string;
}

export const TIPOS_DOCUMENTO: TipoDocumento[] = ['NINGUNO', 'DNI', 'RUC', 'CE', 'PASAPORTE'];

export function clienteVacio(): ClienteFormulario {
  return { nombre: '', tipo_documento: 'NINGUNO', numero_documento: '',
           telefono: '', email: '', direccion: '', notas: '' };
}
