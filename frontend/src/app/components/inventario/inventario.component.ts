import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { firstValueFrom } from 'rxjs';
import { InventarioService } from '../../services/inventario.service';
import { InventarioProductosComponent } from './inventario-productos.component';
import { InventarioAlertasComponent } from './inventario-alertas.component';
import { InventarioMovimientosComponent } from './inventario-movimientos.component';
import { InventarioComprasComponent } from './inventario-compras.component';
import { InventarioCategoriasComponent } from './inventario-categorias.component';

type Vista = 'productos' | 'alertas' | 'movimientos' | 'compras' | 'categorias';

/** Contenedor del módulo Inventario: pestañas y contador de alertas de stock bajo. */
@Component({
  selector: 'app-inventario',
  standalone: true,
  imports: [CommonModule, InventarioProductosComponent, InventarioAlertasComponent,
            InventarioMovimientosComponent, InventarioComprasComponent, InventarioCategoriasComponent],
  template: `
    <div class="m-tabs">
      <button class="m-tab" [class.activo]="vista === 'productos'"   (click)="ir('productos')">Productos</button>
      <button class="m-tab" [class.activo]="vista === 'alertas'"     (click)="ir('alertas')">
        Alertas de stock<span class="m-insignia" *ngIf="alertas > 0">{{ alertas }}</span></button>
      <button class="m-tab" [class.activo]="vista === 'movimientos'" (click)="ir('movimientos')">Movimientos</button>
      <button class="m-tab" [class.activo]="vista === 'compras'"     (click)="ir('compras')">Compras</button>
      <button class="m-tab" [class.activo]="vista === 'categorias'"  (click)="ir('categorias')">Categorías</button>
    </div>

    <app-inventario-productos   *ngIf="vista === 'productos'"   (cambio)="contarAlertas()" (verMovimientos)="abrirMovimientos($event)" />
    <app-inventario-alertas     *ngIf="vista === 'alertas'"     (cambio)="alertas = $event" />
    <app-inventario-movimientos *ngIf="vista === 'movimientos'" [productoInicial]="productoMovimientos" (cambio)="contarAlertas()" />
    <app-inventario-compras     *ngIf="vista === 'compras'"     (cambio)="contarAlertas()" />
    <app-inventario-categorias  *ngIf="vista === 'categorias'" />
  `,
})
export class InventarioComponent implements OnInit {
  private svc = inject(InventarioService);

  vista: Vista = 'productos';
  alertas = 0;
  productoMovimientos: number | null = null;

  ngOnInit() { this.contarAlertas(); }

  ir(vista: Vista) {
    this.productoMovimientos = null;
    this.vista = vista;
  }

  abrirMovimientos(productoId: number) {
    this.productoMovimientos = productoId;
    this.vista = 'movimientos';
  }

  async contarAlertas() {
    try { this.alertas = (await firstValueFrom(this.svc.alertas())).total; } catch { /* sin datos */ }
  }
}
