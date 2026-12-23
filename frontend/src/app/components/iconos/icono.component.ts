import { ChangeDetectionStrategy, Component, Input } from '@angular/core';
import { ICONOS, NombreIcono } from './iconos';

/**
 * Icono outline reutilizable: <app-icono nombre="usuario" />.
 *
 * Responsabilidad: dibujar un icono del catálogo (iconos.ts) con trazo lineal.
 * Es decorativo (aria-hidden): el texto accesible lo aportan el <label>, el
 * aria-label del botón o el texto visible que lo acompaña.
 */
@Component({
  selector: 'app-icono',
  standalone: true,
  changeDetection: ChangeDetectionStrategy.OnPush,
  template: `
    <svg [attr.width]="tamano" [attr.height]="tamano" viewBox="0 0 24 24"
         fill="none" stroke="currentColor" [attr.stroke-width]="grosor"
         stroke-linecap="round" stroke-linejoin="round"
         aria-hidden="true" focusable="false">
      @for (d of trazos; track $index) { <path [attr.d]="d" /> }
    </svg>
  `,
  styles: [':host{display:inline-flex;flex-shrink:0;line-height:0}'],
})
export class IconoComponent {
  @Input({ required: true }) nombre!: NombreIcono;
  @Input() tamano = 20;
  @Input() grosor = 1.75;

  get trazos(): readonly string[] {
    return ICONOS[this.nombre] ?? [];
  }
}
