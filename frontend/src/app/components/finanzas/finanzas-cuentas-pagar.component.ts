import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { FinanzasService } from '../../services/finanzas.service';
import { CuentaPagar, CuentasPagar, PagoProveedor } from '../../models/finanzas.models';
import { METODOS_PAGO, etiquetaMetodoPago, mensajeError } from '../../models/metodos-pago';

/** RF-09: cuentas por pagar a proveedores (compras a crédito) con vencimientos y registro de pagos. */
@Component({
  selector: 'app-finanzas-cuentas-pagar',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <ng-container *ngIf="datos">
      <div class="m-resumen">
        <div class="m-dato m-deuda"><span>Total por pagar</span><strong>S/ {{ datos.total | number:'1.2-2' }}</strong></div>
        <div class="m-dato" [class.m-deuda]="datos.vencido > 0"><span>Vencido</span><strong>S/ {{ datos.vencido | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>Por vencer</span><strong>S/ {{ datos.por_vencer | number:'1.2-2' }}</strong></div>
      </div>

      <div class="m-tarjeta" *ngIf="pagando">
        <h3>Pagar a {{ pagando.proveedor }} — compra {{ pagando.numero }}</h3>
        <div class="m-form">
          <label>Monto (S/) <small>saldo S/ {{ pagando.saldo | number:'1.2-2' }}</small>
            <input type="number" min="0.01" [max]="pagando.saldo" step="0.01" [(ngModel)]="monto"></label>
          <label>Método de pago
            <select [(ngModel)]="metodoPago"><option *ngFor="let m of metodos" [value]="m.valor">{{ m.etiqueta }}</option></select>
          </label>
          <label class="m-ancho">Notas <input [(ngModel)]="notas" maxlength="300" placeholder="N.º de operación, factura…"></label>
        </div>
        <div class="m-acciones">
          <button class="m-btn m-btn-primario" [disabled]="guardando || !(monto > 0)" (click)="pagar()">
            {{ guardando ? 'Registrando…' : 'Registrar pago' }}</button>
          <button class="m-btn m-btn-secundario" (click)="pagando = null">Cancelar</button>
        </div>
      </div>

      <div *ngIf="datos.cuentas.length === 0" class="m-vacio">No hay deudas con proveedores.</div>
      <div class="m-tabla-envoltura" *ngIf="datos.cuentas.length > 0">
        <table class="m-tabla">
          <thead><tr><th>Proveedor</th><th>Compra</th><th>Orden</th><th>Vencimiento</th><th class="m-der">Total</th>
                     <th class="m-der">Pagado</th><th class="m-der">Saldo</th><th></th></tr></thead>
          <tbody>
            <tr *ngFor="let c of datos.cuentas">
              <td>{{ c.proveedor }}</td>
              <td>{{ c.numero }}</td>
              <td>{{ c.orden_numero || 'Directa' }}</td>
              <td>
                <span *ngIf="c.fecha_vencimiento" class="m-etiqueta" [ngClass]="c.vencida ? 'm-alerta' : (c.dias_para_vencer ?? 99) <= 3 ? 'm-aviso' : 'm-neutro'">
                  {{ c.fecha_vencimiento | date:'dd/MM/yy' }}
                  {{ c.vencida ? '(vencida)' : '(' + c.dias_para_vencer + ' d)' }}</span>
              </td>
              <td class="m-der">{{ c.total | number:'1.2-2' }}</td>
              <td class="m-der">{{ c.pagado | number:'1.2-2' }}</td>
              <td class="m-der"><strong>{{ c.saldo | number:'1.2-2' }}</strong></td>
              <td><button class="m-btn m-btn-secundario m-btn-sm" (click)="abrirPago(c)">Pagar</button></td>
            </tr>
          </tbody>
        </table>
      </div>

      <h3 style="font-size:1rem;margin:1.2rem 0 .6rem">Últimos pagos a proveedores</h3>
      <div *ngIf="pagos.length === 0" class="ayuda">Aún no hay pagos registrados.</div>
      <table class="m-tabla" *ngIf="pagos.length > 0">
        <thead><tr><th>Fecha</th><th>Proveedor</th><th>Compra</th><th>Método</th><th class="m-der">Monto</th><th>Usuario</th></tr></thead>
        <tbody>
          <tr *ngFor="let p of pagos">
            <td>{{ p.fecha | date:'dd/MM/yy HH:mm' }}</td><td>{{ p.proveedor }}</td><td>{{ p.compra_numero }}</td>
            <td>{{ metodo(p.metodo_pago) }}</td><td class="m-der">S/ {{ p.monto | number:'1.2-2' }}</td><td>{{ p.usuario }}</td>
          </tr>
        </tbody>
      </table>
    </ng-container>
  `,
})
export class FinanzasCuentasPagarComponent implements OnInit {
  private svc = inject(FinanzasService);

  datos: CuentasPagar | null = null;
  pagos: PagoProveedor[] = [];
  pagando: CuentaPagar | null = null;
  monto = 0;
  metodoPago = 'transferencia';
  notas = '';
  metodos = METODOS_PAGO;
  guardando = false;
  error = '';
  exito = '';
  metodo = etiquetaMetodoPago;

  ngOnInit() { this.cargar(); }

  async cargar() {
    try {
      [this.datos, this.pagos] = await Promise.all([
        firstValueFrom(this.svc.cuentasPagar()), firstValueFrom(this.svc.pagosProveedores())]);
    } catch (e) {
      this.error = mensajeError(e, 'No se pudieron cargar las cuentas por pagar.');
    }
  }

  abrirPago(c: CuentaPagar) {
    this.pagando = c;
    this.monto = c.saldo;
    this.notas = '';
    this.exito = '';
  }

  async pagar() {
    const c = this.pagando!;
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      const r = await firstValueFrom(this.svc.pagarProveedor(
        { compra_id: c.compra_id, monto: Number(this.monto), metodo_pago: this.metodoPago, notas: this.notas }));
      this.exito = `Pago registrado a la compra ${r.numero}. Saldo restante: S/ ${r.saldo_restante.toFixed(2)}.`;
      this.pagando = null;
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo registrar el pago.');
    } finally {
      this.guardando = false;
    }
  }
}
