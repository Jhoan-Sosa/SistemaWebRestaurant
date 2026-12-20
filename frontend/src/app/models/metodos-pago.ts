// Métodos de pago aceptados (espejo de backend/ventas_metodo_pago.py).
// Compartido por Ventas (RF-05) y los abonos de Clientes (RF-07).

export const METODOS_PAGO: { valor: string; etiqueta: string }[] = [
  { valor: 'efectivo',      etiqueta: 'Efectivo' },
  { valor: 'tarjeta',       etiqueta: 'Tarjeta' },
  { valor: 'transferencia', etiqueta: 'Transferencia bancaria' },
  { valor: 'yape',          etiqueta: 'Yape' },
  { valor: 'plin',          etiqueta: 'Plin' },
];

export function etiquetaMetodoPago(valor: string): string {
  return METODOS_PAGO.find(m => m.valor === valor)?.etiqueta ?? valor;
}

/** Extrae el mensaje de error que devuelve la API Flask ({ error: '...' }). */
export function mensajeError(e: any, porDefecto: string): string {
  return e?.error?.error ?? porDefecto;
}
