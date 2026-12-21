// Modelos de RF-09 (finanzas) y utilidades de período compartidas con RF-10 (reportes).
// Reflejan las respuestas JSON de finanzas_rutas.py.

export type TipoMovimientoFinanciero = 'ingreso' | 'egreso';

export interface Grupo { clave: string; cantidad: number; total: number; etiqueta?: string; }

export interface MovimientoFlujo {
  fecha: string;
  momento: string;
  origen: string;            // venta | cobro_cliente | compra | pago_proveedor | manual
  referencia_id: number;
  referencia: string;
  concepto: string;
  metodo_pago: string;
  monto: number;
  tipo?: TipoMovimientoFinanciero;
}

export interface ResumenFlujo {
  desde: string;
  hasta: string;
  total: number;
  por_origen: Grupo[];
  por_metodo: Grupo[];
  movimientos: MovimientoFlujo[];
}

export interface NuevoMovimiento {
  categoria: string;
  concepto: string;
  monto: number;
  metodo_pago: string;
  fecha?: string;
  notas?: string;
}

export interface OpcionesFinanzas {
  categorias: Record<TipoMovimientoFinanciero, string[]>;
  origenes_ingreso: Record<string, string>;
  origenes_egreso: Record<string, string>;
  metodos_pago: string[];
}

export interface Balance {
  desde: string;
  hasta: string;
  ingresos: { total: number; por_origen: Grupo[]; por_metodo: Grupo[] };
  egresos:  { total: number; por_origen: Grupo[]; por_metodo: Grupo[] };
  resultado: number;
  devengado: { ventas: { cantidad: number; total: number }; compras: { cantidad: number; total: number }; resultado: number };
  cuentas_por_cobrar: number;
  cuentas_por_pagar: number;
}

export interface CuentaCobrar {
  venta_id: number; numero: string; fecha: string; total: number; cliente_id: number; cliente: string;
  telefono: string; pagado: number; saldo: number; dias: number; tramo: string;
}

export interface CuentasCobrar {
  total: number;
  cuentas: CuentaCobrar[];
  por_cliente: { cliente_id: number; cliente: string; telefono: string; ventas: number; saldo: number; dias_max: number }[];
  por_antiguedad: { tramo: string; saldo: number }[];
}

export interface CuentaPagar {
  compra_id: number; numero: string; fecha: string; total: number; proveedor_id: number | null; proveedor: string;
  orden_numero: string | null; fecha_vencimiento: string | null; pagado: number; saldo: number;
  dias_para_vencer: number | null; vencida: boolean;
}

export interface CuentasPagar {
  total: number;
  vencido: number;
  por_vencer: number;
  cuentas: CuentaPagar[];
  por_proveedor: { proveedor_id: number | null; proveedor: string; compras: number; saldo: number; vencido: number }[];
}

export interface PagoProveedor {
  id: number; compra_id: number; compra_numero: string; proveedor_id: number | null; proveedor: string;
  monto: number; metodo_pago: string; notas: string; fecha: string; usuario: string | null;
}

export interface Caja {
  id: number; fecha: string; estado: 'abierta' | 'cerrada'; monto_apertura: number;
  monto_esperado: number | null; monto_contado: number | null; diferencia: number | null;
  abierta_en: string; cerrada_en: string | null; abierta_por: string | null; cerrada_por: string | null;
  abierta_por_nombre?: string | null; cerrada_por_nombre?: string | null;
  notas_apertura?: string; notas_cierre?: string;
}

export interface ResumenCaja {
  fecha: string;
  estado: 'sin_abrir' | 'abierta' | 'cerrada';
  es_hoy: boolean;
  caja: Caja | null;
  monto_apertura: number;
  ingresos_efectivo: number;
  egresos_efectivo: number;
  ingresos_por_origen: Grupo[];
  egresos_por_origen: Grupo[];
  efectivo_esperado: number;
  movimientos: MovimientoFlujo[];
}

export const ETIQUETAS_ORIGEN: Record<string, string> = {
  venta: 'Venta al contado', cobro_cliente: 'Cobro a cliente', manual: 'Manual',
  compra: 'Compra al contado', pago_proveedor: 'Pago a proveedor',
};

export const ETIQUETAS_CATEGORIA: Record<string, string> = {
  aporte_capital: 'Aporte de capital', prestamo_recibido: 'Préstamo recibido', propinas: 'Propinas',
  servicios_extra: 'Servicios extra', otros_ingresos: 'Otros ingresos',
  alquiler: 'Alquiler', servicios_basicos: 'Servicios básicos (luz, agua, gas)', sueldos: 'Sueldos',
  impuestos: 'Impuestos', mantenimiento: 'Mantenimiento', transporte: 'Transporte', marketing: 'Marketing',
  insumos_menores: 'Insumos menores', otros_egresos: 'Otros egresos',
};

export interface Periodo { desde: string; hasta: string; }

/** Fecha local en formato AAAA-MM-DD. */
export function fechaIso(d: Date = new Date()): string {
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const dia = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${dia}`;
}

/** Del 1.º del mes actual a hoy (mismo valor por defecto que el backend). */
export function periodoMesActual(): Periodo {
  const hoy = new Date();
  return { desde: fechaIso(new Date(hoy.getFullYear(), hoy.getMonth(), 1)), hasta: fechaIso(hoy) };
}
