import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ComprasOrdenesComponent } from './compras-ordenes.component';
import { ComprasProveedoresComponent } from './compras-proveedores.component';
import { ComprasHistorialComponent } from './compras-historial.component';

type Vista = 'ordenes' | 'recepcion' | 'proveedores' | 'historial';

/** Contenedor del módulo Compras y proveedores: órdenes, recepción de mercancía, proveedores e historial. */
@Component({
  selector: 'app-compras',
  standalone: true,
  imports: [CommonModule, ComprasOrdenesComponent, ComprasProveedoresComponent, ComprasHistorialComponent],
  template: `
    <div class="m-tabs">
      <button class="m-tab" [class.activo]="vista === 'ordenes'"     (click)="vista = 'ordenes'">Órdenes de compra</button>
      <button class="m-tab" [class.activo]="vista === 'recepcion'"   (click)="vista = 'recepcion'">Recepción de mercancía</button>
      <button class="m-tab" [class.activo]="vista === 'proveedores'" (click)="vista = 'proveedores'">Proveedores</button>
      <button class="m-tab" [class.activo]="vista === 'historial'"   (click)="vista = 'historial'">Compras registradas</button>
    </div>
    <app-compras-ordenes     *ngIf="vista === 'ordenes'" />
    <app-compras-ordenes     *ngIf="vista === 'recepcion'" [soloRecepcion]="true" />
    <app-compras-proveedores *ngIf="vista === 'proveedores'" />
    <app-compras-historial   *ngIf="vista === 'historial'" />
  `,
})
export class ComprasComponent {
  vista: Vista = 'ordenes';
}
