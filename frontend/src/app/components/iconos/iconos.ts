/**
 * Catálogo de iconos outline (lineales) del sistema.
 *
 * Responsabilidad: definir cada icono como una lista de trazos SVG
 * (atributo `d` de <path>) sobre una cuadrícula de 24×24. Se dibujan con
 * `stroke="currentColor"` y `fill="none"`, así heredan el color del texto y
 * nunca se ven sólidos. Los renderiza IconoComponent (icono.component.ts).
 */

/** Círculo como trazo de path (dos arcos). */
function circulo(cx: number, cy: number, r: number): string {
  return `M${cx - r} ${cy}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
}

/** Rectángulo con esquinas redondeadas como trazo de path. */
function rectangulo(x: number, y: number, w: number, h: number, rx: number): string {
  return `M${x + rx} ${y}h${w - 2 * rx}a${rx} ${rx} 0 0 1 ${rx} ${rx}v${h - 2 * rx}` +
         `a${rx} ${rx} 0 0 1 ${-rx} ${rx}h${-(w - 2 * rx)}a${rx} ${rx} 0 0 1 ${-rx} ${-rx}` +
         `v${-(h - 2 * rx)}a${rx} ${rx} 0 0 1 ${rx} ${-rx}z`;
}

export const ICONOS = {
  usuario:        [circulo(12, 8, 4), 'M4 21a8 8 0 0 1 16 0'],
  'usuario-mas':  [circulo(9, 8, 4), 'M2 21a7 7 0 0 1 14 0', 'M19 8v6', 'M16 11h6'],
  usuarios:       [circulo(9, 8, 3.5), 'M2.5 20a6.5 6.5 0 0 1 13 0', 'M16 4.5a3.5 3.5 0 0 1 0 7', 'M18 14a6.5 6.5 0 0 1 3.5 6'],
  'tarjeta-id':   [rectangulo(3, 4, 18, 16, 2), circulo(9, 10, 2), 'M6 16a3 3 0 0 1 6 0', 'M15 9h3', 'M15 13h3'],
  candado:        [rectangulo(4, 11, 16, 10, 2), 'M8 11V7a4 4 0 0 1 8 0v4', 'M12 15v2'],
  correo:         [rectangulo(3, 5, 18, 14, 2), 'm3 7 9 6 9-6'],
  ojo:            ['M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z', circulo(12, 12, 3)],
  'ojo-cerrado':  ['M3 3l18 18', 'M10.6 5.1A10.4 10.4 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-2.2 3.2',
                   'M6.6 6.6C3.9 8.4 2 12 2 12s3.5 7 10 7a9.8 9.8 0 0 0 5.4-1.6', 'M9.9 9.9a3 3 0 0 0 4.2 4.2'],
  escudo:         ['M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z', 'm9 12 2 2 4-4'],
  entrar:         ['M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4', 'M10 17l5-5-5-5', 'M15 12H3'],
  salir:          ['M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4', 'M16 17l5-5-5-5', 'M21 12H9'],
  alerta:         [circulo(12, 12, 9), 'M12 8v4', 'M12 16h.01'],
  info:           [circulo(12, 12, 9), 'M12 16v-4', 'M12 8h.01'],
  'check-circulo':[circulo(12, 12, 9), 'm8 12 3 3 5-6'],
  check:          ['m5 12 5 5 9-11'],
  cerrar:         ['M18 6 6 18', 'M6 6l12 12'],
  reloj:          [circulo(12, 12, 9), 'M12 7v5l3 2'],
  cargando:       ['M21 12a9 9 0 1 1-6.2-8.6'],
  utensilios:     ['M7 2v20', 'M4 2v6a3 3 0 0 0 6 0V2', 'M18 22V2c-2.5 1.5-4 4-4 7v4h4'],
  grafico:        ['M3 3v18h18', 'M7 15l4-4 3 3 5-6'],
  caja:           ['M3 7l9-4 9 4-9 4z', 'M3 7v10l9 4 9-4V7', 'M12 11v10'],
} as const satisfies Record<string, readonly string[]>;

export type NombreIcono = keyof typeof ICONOS;
