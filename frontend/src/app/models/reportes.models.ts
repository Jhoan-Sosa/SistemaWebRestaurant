// Modelos de RF-10 (reportes). Todos los reportes comparten esta estructura
// (backend: reportes_formato.py), así un único visor muestra cualquiera.

export type FormatoValor = 'texto' | 'entero' | 'moneda' | 'porcentaje' | 'fecha';
export type FormatoExportacion = 'pdf' | 'excel';

export interface ReporteCatalogo { tipo: string; nombre: string; usa_periodo: boolean; descripcion: string; }

export interface ColumnaReporte { clave: string; titulo: string; formato: FormatoValor; }

export interface TablaReporte {
  titulo: string;
  columnas: ColumnaReporte[];
  filas: Record<string, any>[];
  totales: Record<string, any> | null;
}

export interface Reporte {
  tipo: string;
  titulo: string;
  subtitulo: string;
  generado_en: string;
  resumen: { etiqueta: string; valor: any; formato: FormatoValor }[];
  tablas: TablaReporte[];
}

export interface ParametrosReporte {
  desde?: string;
  hasta?: string;
  agrupar?: 'dia' | 'semana' | 'mes';
  limite?: number;
}
