import { Component, EventEmitter, Input, Output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Periodo, fechaIso } from '../../models/finanzas.models';

/** Filtro de período (desde/hasta) con atajos; compartido por Finanzas (RF-09) y Reportes (RF-10). */
@Component({
  selector: 'app-periodo-filtro',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <label class="m-check">Desde <input type="date" [(ngModel)]="periodo.desde" [max]="periodo.hasta"></label>
    <label class="m-check">Hasta <input type="date" [(ngModel)]="periodo.hasta" [min]="periodo.desde"></label>
    <select (change)="atajo($any($event.target).value); $any($event.target).value = ''">
      <option value="">Atajos…</option>
      <option value="hoy">Hoy</option>
      <option value="7">Últimos 7 días</option>
      <option value="mes">Este mes</option>
      <option value="mes_anterior">Mes anterior</option>
      <option value="anio">Este año</option>
    </select>
    <button class="m-btn m-btn-primario" [disabled]="!periodo.desde || !periodo.hasta" (click)="aplicar.emit(periodo)">
      {{ textoBoton }}</button>
  `,
  styles: [':host { display: contents }'],
})
export class PeriodoFiltroComponent {
  @Input() periodo!: Periodo;
  @Input() textoBoton = 'Consultar';
  @Output() aplicar = new EventEmitter<Periodo>();

  atajo(valor: string) {
    const hoy = new Date();
    const a = hoy.getFullYear(), m = hoy.getMonth();
    const rangos: Record<string, [Date, Date]> = {
      hoy: [hoy, hoy],
      '7': [new Date(a, m, hoy.getDate() - 6), hoy],
      mes: [new Date(a, m, 1), hoy],
      mes_anterior: [new Date(a, m - 1, 1), new Date(a, m, 0)],
      anio: [new Date(a, 0, 1), hoy],
    };
    const r = rangos[valor];
    if (!r) return;
    this.periodo.desde = fechaIso(r[0]);
    this.periodo.hasta = fechaIso(r[1]);
    this.aplicar.emit(this.periodo);
  }
}
