import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { firstValueFrom } from 'rxjs';
import { FinanzasService } from '../../services/finanzas.service';
import { Balance, Periodo, periodoMesActual } from '../../models/finanzas.models';
import { etiquetaMetodoPago, mensajeError } from '../../models/metodos-pago';
import { PeriodoFiltroComponent } from '../compartidos/periodo-filtro.component';

/** RF-09: balance del período (flujo de caja, devengado y saldos de cuentas por cobrar/pagar). */
@Component({
  selector: 'app-finanzas-balance',
  standalone: true,
  imports: [CommonModule, PeriodoFiltroComponent],
  template: `
    <div class="m-barra"><app-periodo-filtro [periodo]="periodo" (aplicar)="cargar()" /></div>
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>

    <ng-container *ngIf="b">
      <div class="m-resumen">
        <div class="m-dato"><span>Ingresos (cobrado)</span><strong class="m-entrada">S/ {{ b.ingresos.total | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>Egresos (pagado)</span><strong class="m-salida">S/ {{ b.egresos.total | number:'1.2-2' }}</strong></div>
        <div class="m-dato" [class.m-deuda]="b.resultado < 0"><span>Resultado del período</span>
          <strong>S/ {{ b.resultado | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>Por cobrar (hoy)</span><strong>S/ {{ b.cuentas_por_cobrar | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>Por pagar (hoy)</span><strong>S/ {{ b.cuentas_por_pagar | number:'1.2-2' }}</strong></div>
      </div>

      <div class="m-columnas">
        <div class="m-tarjeta">
          <h3>Ingresos por origen</h3>
          <div *ngIf="b.ingresos.por_origen.length === 0" class="ayuda">Sin ingresos en el período.</div>
          <table class="m-tabla" *ngIf="b.ingresos.por_origen.length > 0">
            <tbody>
              <tr *ngFor="let g of b.ingresos.por_origen"><td>{{ g.etiqueta }}</td><td class="m-der">{{ g.cantidad }}</td>
                <td class="m-der">S/ {{ g.total | number:'1.2-2' }}</td></tr>
            </tbody>
          </table>
          <h3 style="margin-top:1rem">Por método de pago</h3>
          <table class="m-tabla">
            <tbody><tr *ngFor="let g of b.ingresos.por_metodo"><td>{{ metodo(g.clave) }}</td>
              <td class="m-der">S/ {{ g.total | number:'1.2-2' }}</td></tr></tbody>
          </table>
        </div>
        <div class="m-tarjeta">
          <h3>Egresos por origen</h3>
          <div *ngIf="b.egresos.por_origen.length === 0" class="ayuda">Sin egresos en el período.</div>
          <table class="m-tabla" *ngIf="b.egresos.por_origen.length > 0">
            <tbody>
              <tr *ngFor="let g of b.egresos.por_origen"><td>{{ g.etiqueta }}</td><td class="m-der">{{ g.cantidad }}</td>
                <td class="m-der">S/ {{ g.total | number:'1.2-2' }}</td></tr>
            </tbody>
          </table>
          <h3 style="margin-top:1rem">Por método de pago</h3>
          <table class="m-tabla">
            <tbody><tr *ngFor="let g of b.egresos.por_metodo"><td>{{ metodo(g.clave) }}</td>
              <td class="m-der">S/ {{ g.total | number:'1.2-2' }}</td></tr></tbody>
          </table>
        </div>
        <div class="m-tarjeta">
          <h3>Devengado (vendido y comprado)</h3>
          <table class="m-tabla">
            <tbody>
              <tr><td>Ventas activas ({{ b.devengado.ventas.cantidad }})</td><td class="m-der">S/ {{ b.devengado.ventas.total | number:'1.2-2' }}</td></tr>
              <tr><td>Compras ({{ b.devengado.compras.cantidad }})</td><td class="m-der">S/ {{ b.devengado.compras.total | number:'1.2-2' }}</td></tr>
              <tr><td><strong>Diferencia</strong></td><td class="m-der"><strong>S/ {{ b.devengado.resultado | number:'1.2-2' }}</strong></td></tr>
            </tbody>
          </table>
          <p class="ayuda" style="margin-top:.8rem">El flujo de caja sólo cuenta lo cobrado y pagado; las ventas y compras a
            crédito pendientes figuran en cuentas por cobrar/pagar.</p>
        </div>
      </div>
    </ng-container>
  `,
})
export class FinanzasBalanceComponent implements OnInit {
  private svc = inject(FinanzasService);
  periodo: Periodo = periodoMesActual();
  b: Balance | null = null;
  error = '';
  metodo = etiquetaMetodoPago;

  ngOnInit() { this.cargar(); }

  async cargar() {
    this.error = '';
    try { this.b = await firstValueFrom(this.svc.balance(this.periodo)); }
    catch (e) { this.error = mensajeError(e, 'No se pudo calcular el balance.'); }
  }
}
