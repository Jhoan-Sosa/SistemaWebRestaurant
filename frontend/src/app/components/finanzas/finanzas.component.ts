import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FinanzasBalanceComponent } from './finanzas-balance.component';
import { FinanzasMovimientosComponent } from './finanzas-movimientos.component';
import { FinanzasCuentasCobrarComponent } from './finanzas-cuentas-cobrar.component';
import { FinanzasCuentasPagarComponent } from './finanzas-cuentas-pagar.component';
import { FinanzasCajaComponent } from './finanzas-caja.component';

type Vista = 'balance' | 'ingresos' | 'egresos' | 'cobrar' | 'pagar' | 'caja';

/** Contenedor de RF-09 (Finanzas): balance, ingresos, egresos, cuentas por cobrar/pagar y caja diaria. */
@Component({
  selector: 'app-finanzas',
  standalone: true,
  imports: [CommonModule, FinanzasBalanceComponent, FinanzasMovimientosComponent,
            FinanzasCuentasCobrarComponent, FinanzasCuentasPagarComponent, FinanzasCajaComponent],
  template: `
    <div class="m-tabs">
      <button class="m-tab" [class.activo]="vista === 'balance'"  (click)="vista = 'balance'">Balance</button>
      <button class="m-tab" [class.activo]="vista === 'caja'"     (click)="vista = 'caja'">Caja diaria</button>
      <button class="m-tab" [class.activo]="vista === 'ingresos'" (click)="vista = 'ingresos'">Ingresos</button>
      <button class="m-tab" [class.activo]="vista === 'egresos'"  (click)="vista = 'egresos'">Egresos</button>
      <button class="m-tab" [class.activo]="vista === 'cobrar'"   (click)="vista = 'cobrar'">Cuentas por cobrar</button>
      <button class="m-tab" [class.activo]="vista === 'pagar'"    (click)="vista = 'pagar'">Cuentas por pagar</button>
    </div>
    <app-finanzas-balance         *ngIf="vista === 'balance'" />
    <app-finanzas-caja            *ngIf="vista === 'caja'" />
    <app-finanzas-movimientos     *ngIf="vista === 'ingresos'" tipo="ingreso" />
    <app-finanzas-movimientos     *ngIf="vista === 'egresos'"  tipo="egreso" />
    <app-finanzas-cuentas-cobrar  *ngIf="vista === 'cobrar'" />
    <app-finanzas-cuentas-pagar   *ngIf="vista === 'pagar'" />
  `,
})
export class FinanzasComponent {
  vista: Vista = 'balance';
}
