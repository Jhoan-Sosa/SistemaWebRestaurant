import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { FinanzasService } from '../../services/finanzas.service';
import { ClientesService } from '../../services/clientes.service';
import { CuentaCobrar, CuentasCobrar } from '../../models/finanzas.models';
import { METODOS_PAGO, mensajeError } from '../../models/metodos-pago';

/** RF-09: cuentas por cobrar (ventas a crédito pendientes) con antigüedad y registro de cobros (abonos RF-07). */
@Component({
  selector: 'app-finanzas-cuentas-cobrar',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <ng-container *ngIf="datos">
      <div class="m-resumen">
        <div class="m-dato m-deuda"><span>Total por cobrar</span><strong>S/ {{ datos.total | number:'1.2-2' }}</strong></div>
        <div class="m-dato" *ngFor="let t of datos.por_antiguedad"><span>{{ t.tramo }} días</span>
          <strong>S/ {{ t.saldo | number:'1.2-2' }}</strong></div>
      </div>

      <div class="m-tarjeta" *ngIf="cobrando">
        <h3>Registrar cobro — {{ cobrando.cliente }} · venta {{ cobrando.numero }}</h3>
        <div class="m-form">
          <label>Monto (S/) <small>saldo S/ {{ cobrando.saldo | number:'1.2-2' }}</small>
            <input type="number" min="0.01" [max]="cobrando.saldo" step="0.01" [(ngModel)]="monto"></label>
          <label>Método de pago
            <select [(ngModel)]="metodoPago"><option *ngFor="let m of metodos" [value]="m.valor">{{ m.etiqueta }}</option></select>
          </label>
        </div>
        <div class="m-acciones">
          <button class="m-btn m-btn-primario" [disabled]="guardando || !(monto > 0)" (click)="cobrar()">
            {{ guardando ? 'Registrando…' : 'Registrar cobro' }}</button>
          <button class="m-btn m-btn-secundario" (click)="cobrando = null">Cancelar</button>
        </div>
      </div>

      <div *ngIf="datos.cuentas.length === 0" class="m-vacio">No hay cuentas por cobrar. 🎉</div>
      <div class="m-tabla-envoltura" *ngIf="datos.cuentas.length > 0">
        <table class="m-tabla">
          <thead><tr><th>Cliente</th><th>Venta</th><th>Fecha</th><th class="m-der">Días</th><th class="m-der">Total</th>
                     <th class="m-der">Pagado</th><th class="m-der">Saldo</th><th></th></tr></thead>
          <tbody>
            <tr *ngFor="let c of datos.cuentas">
              <td>{{ c.cliente }}<br><small class="ayuda">{{ c.telefono }}</small></td>
              <td>{{ c.numero }}</td>
              <td>{{ c.fecha | date:'dd/MM/yy' }}</td>
              <td class="m-der"><span class="m-etiqueta" [ngClass]="c.dias > 60 ? 'm-alerta' : c.dias > 30 ? 'm-aviso' : 'm-neutro'">{{ c.dias }}</span></td>
              <td class="m-der">{{ c.total | number:'1.2-2' }}</td>
              <td class="m-der">{{ c.pagado | number:'1.2-2' }}</td>
              <td class="m-der"><strong>{{ c.saldo | number:'1.2-2' }}</strong></td>
              <td><button class="m-btn m-btn-secundario m-btn-sm" (click)="abrirCobro(c)">Cobrar</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </ng-container>
  `,
})
export class FinanzasCuentasCobrarComponent implements OnInit {
  private svc = inject(FinanzasService);
  private clientesSvc = inject(ClientesService);

  datos: CuentasCobrar | null = null;
  cobrando: CuentaCobrar | null = null;
  monto = 0;
  metodoPago = 'efectivo';
  metodos = METODOS_PAGO;
  guardando = false;
  error = '';
  exito = '';

  ngOnInit() { this.cargar(); }

  async cargar() {
    try { this.datos = await firstValueFrom(this.svc.cuentasCobrar()); }
    catch (e) { this.error = mensajeError(e, 'No se pudieron cargar las cuentas por cobrar.'); }
  }

  abrirCobro(c: CuentaCobrar) {
    this.cobrando = c;
    this.monto = c.saldo;
    this.exito = '';
  }

  async cobrar() {
    const c = this.cobrando!;
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      const r = await firstValueFrom(this.clientesSvc.registrarPago(c.cliente_id,
        { monto: Number(this.monto), metodo_pago: this.metodoPago, venta_id: c.venta_id }));
      this.exito = `Cobro registrado. Saldo restante de ${c.cliente}: S/ ${r.saldo_restante.toFixed(2)}.`;
      this.cobrando = null;
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo registrar el cobro.');
    } finally {
      this.guardando = false;
    }
  }
}
