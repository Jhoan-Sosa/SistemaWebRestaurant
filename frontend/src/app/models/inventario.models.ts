// Modelos de dominio de la Gestión de inventario y productos.
// Reflejan las respuestas JSON de inventario_rutas.py y compras_rutas.py.

export interface ProductoInventario {
  id: number;
  codigo: string;
  nombre: string;
  descripcion: string;
  precio_unitario: number;
  stock: number;
  categoria: string;
  activo: boolean;
  stock_minimo: number | null;   // umbral propio (null = usa el global)
  umbral: number;                // umbral efectivo
  stock_bajo: boolean;
  creado_en: string;
  actualizado_en: string;
}

export interface ProductoFormulario {
  codigo?: string;
  nombre: string;
  descripcion?: string;
  precio_unitario: number;
  stock: number;
  categoria: string;
  stock_minimo?: number | null;
}

export interface Categoria {
  id: number;
  nombre: string;
  descripcion: string;
  productos: number;
}

export interface AlertasStock {
  umbral_global: number;
  total: number;
  productos: (Pick<ProductoInventario, 'id' | 'codigo' | 'nombre' | 'categoria' | 'stock' | 'precio_unitario' | 'umbral'>
              & { umbral_propio: boolean })[];
}

export type TipoMovimiento = 'entrada' | 'salida';

export interface MovimientoInventario {
  id: number;
  producto_id: number;
  producto_nombre: string;
  producto_codigo: string;
  tipo: TipoMovimiento;
  motivo: string;
  cantidad: number;
  stock_anterior: number;
  stock_nuevo: number;
  referencia_tipo: string | null;
  referencia_id: number | null;
  referencia_numero: string | null;
  notas: string;
  creado_en: string;
  usuario: string | null;
}

export interface MovimientoManual {
  producto_id: number;
  tipo: TipoMovimiento;
  cantidad: number;
  motivo: string;
  notas?: string;
}

export interface FiltroMovimientos {
  producto_id?: number;
  tipo?: string;
  motivo?: string;
  limit?: number;
}

export interface Compra {
  id: number;
  numero: string;
  fecha: string;
  proveedor: string;
  total: number;
  notas: string;
  usuario: string;
  items: number;
  // Compras y proveedores (compras_consulta.py)
  proveedor_id?: number | null;
  proveedor_nombre?: string | null;
  orden_id?: number | null;
  orden_numero?: string | null;
  condicion_pago?: 'contado' | 'credito';
  metodo_pago?: string | null;
  fecha_vencimiento?: string | null;
  pagado?: number;
  saldo?: number;
}

export interface NuevaCompra {
  proveedor: string;
  notas: string;
  items: { producto_id: number; cantidad: number; costo_unitario: number }[];
  proveedor_id?: number | null;
  condicion_pago?: 'contado' | 'credito';
  metodo_pago?: string;
  fecha_vencimiento?: string | null;
}

export const ETIQUETAS_MOTIVO: Record<string, string> = {
  stock_inicial:   'Stock inicial',
  venta:           'Venta',
  anulacion_venta: 'Anulación de venta',
  compra:          'Compra',
  ajuste_manual:   'Ajuste manual',
  merma:           'Merma',
  consumo_interno: 'Consumo interno',
  devolucion:      'Devolución',
};

export const MOTIVOS_MANUALES = ['ajuste_manual', 'merma', 'consumo_interno', 'devolucion'];
