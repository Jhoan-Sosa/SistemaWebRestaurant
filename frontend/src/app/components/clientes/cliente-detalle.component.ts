import { Component, EventEmitter, Input, OnChanges, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ClientesService } from '../../services/clientes.service';
import { Cliente, HistorialCliente, NuevoPago, PagoCliente, SaldoCliente } from '../../models/clientes.models';
import { METODOS_PAGO, etiquetaMetodoPago, mensajeError } from '../../models/metodos-pago';

/** RF-07: ficha del cliente con historial de compras, saldo pendiente y registro de abonos. */
@Component({
  selector: 'app-cliente-detalle',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tarjeta" *ngIf="cliente">
      <div class="m-barra">
        <h3 style="margin:0">{{ cliente.nombre }}</h3>
        <span *ngIf="!cliente.activo" class="m-etiqueta m-neutro">De baja</span>
        <span class="m-espacio"></span>
        <button class="m-btn m-btn-secundario m-btn-sm" (click)="editar.emit(cliente)" *ngIf="cliente.activo">Editar</button>
        <button class="m-btn m-btn-peligro m-btn-sm" (click)="eliminar()" *ngIf="cliente.activo">Dar de baja</button>
        <button class="m-btn m-btn-secundario m-btn-sm" (click)="reactivar()" *ngIf="!cliente.activo">Reactivar</button>
        <button class="m-btn m-btn-secundario m-btn-sm" (click)="cerrar.emit()">✕</button>
      </div>

      <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
      <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

      <p class="ayuda" style="margin:0 0 1rem">
        <span *ngIf="cliente.tipo_documento !== 'NINGUNO'">{{ cliente.tipo_documento }} {{ cliente.numero_documento }} · </span>
        <span *ngIf="cliente.telefono">☎ {{ cliente.telefono }} · </span>
        <span *ngIf="cliente.email">✉ {{ cliente.email }} · </span>
        <span *ngIf="cliente.direccion">{{ cliente.direccion }}</span>
      </p>

      <div class="m-resumen" *ngIf="historial">
        <div class="m-dato"><span>Compras activas</span><strong>{{ historial.resumen.compras }}</strong></div>
        <div class="m-dato"><span>Total comprado</span><strong>S/ {{ historial.resumen.total_comprado | number:'1.2-2' }}</strong></div>
        <div class="m-dato" [class.m-deuda]="(saldo?.saldo_pendiente ?? 0) > 0">
          <span>Saldo pendiente</span><strong>S/ {{ (saldo?.saldo_pendiente ?? 0) | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>Última compra</span>
          <strong>{{ historial.resumen.ultima_compra ? (historial.resumen.ultima_compra | date:'dd/MM/yy') : '—' }}</strong></div>
      </div>

      <div class="m-tabs">
        <button class="m-tab" [class.activo]="pestana === 'historial'" (click)="pestana = 'historial'">Historial de compras</button>
        <button class="m-tab" [class.activo]="pestana === 'saldo'" (click)="pestana = 'saldo'">
          Saldo y abonos<span class="m-insignia" *ngIf="(saldo?.ventas_pendientes?.length ?? 0) > 0">{{ saldo?.ventas_pendientes?.length }}</span></button>
        <button class="m-tab" [class.activo]="pestana === 'pagos'" (click)="pestana = 'pagos'">Pagos</button>
      </div>

      <!-- Historial -->
      <ng-container *ngIf="pestana === 'historial' && historial">
        <div *ngIf="historial.ventas.length === 0" class="m-vacio">Este cliente aún no tiene compras.</div>
        <div class="m-tabla-envoltura" *ngIf="historial.ventas.length > 0">
          <table class="m-tabla">
            <thead><tr><th>Venta</th><th>Fecha</th><th>Condición</th><th class="m-der">Total</th>
                       <th class="m-der">Pagado</th><th class="m-der">Saldo</th><th>Estado</th></tr></thead>
            <tbody>
              <tr *ngFor="let v of historial.ventas" [class.m-inactivo]="v.estado === 'anulada'">
                <td>{{ v.numero }}</td>
                <td class="m-nowrap">{{ v.fecha | date:'dd/MM/yy HH:mm' }}</td>
                <td><span class="m-etiqueta" [class.m-aviso]="v.condicion_pago === 'credito'"
                          [class.m-neutro]="v.condicion_pago === 'contado'">{{ v.condicion_pago === 'credito' ? 'Crédito' : 'Contado' }}</span></td>
                <td class="m-der">{{ v.total | number:'1.2-2' }}</td>
                <td class="m-der">{{ v.pagado | number:'1.2-2' }}</td>
                <td class="m-der"><strong *ngIf="v.saldo > 0" class="m-salida">{{ v.saldo | number:'1.2-2' }}</strong>
                                  <span *ngIf="v.saldo <= 0">—</span></td>
                <td><span class="m-etiqueta" [class.m-ok]="v.estado === 'activa'" [class.m-alerta]="v.estado === 'anulada'">{{ v.estado }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </ng-container>

      <!-- Saldo pendiente + abono -->
      <ng-container *ngIf="pestana === 'saldo' && saldo">
        <div *ngIf="saldo.ventas_pendientes.length === 0" class="m-vacio">El cliente no tiene deudas pendientes.</div>
        <ng-container *ngIf="saldo.ventas_pendientes.length > 0">
          <table class="m-tabla">
            <thead><tr><th>Venta</th><th>Fecha</th><th class="m-der">Total</th><th class="m-der">Pagado</th><th class="m-der">Saldo</th></tr></thead>
            <tbody>
              <tr *ngFor="let p of saldo.ventas_pendientes">
                <td>{{ p.numero }}</td>
                <td>{{ p.fecha | date:'dd/MM/yy' }}</td>
                <td class="m-der">{{ p.total | number:'1.2-2' }}</td>
                <td class="m-der">{{ p.pagado | number:'1.2-2' }}</td>
                <td class="m-der"><strong>{{ p.saldo | number:'1.2-2' }}</strong></td>
              </tr>
            </tbody>
          </table>

          <div class="m-tarjeta" style="margin-top:1rem" *ngIf="cliente.activo">
            <h3>Registrar abono</h3>
            <div class="m-form">
              <label>Monto (S/) *
                <input type="number" min="0.01" step="0.01" [max]="saldo.saldo_pendiente" [(ngModel)]="pago.monto">
              </label>
              <label>Método de pago *
                <select [(ngModel)]="pago.metodo_pago">
                  <option *ngFor="let m of metodos" [value]="m.valor">{{ m.etiqueta }}</option>
                </select>
              </label>
              <label>Aplicar a
                <select [(ngModel)]="pago.venta_id">
                  <option [ngValue]="null">Deudas más antiguas primero</option>
                  <option *ngFor="let p of saldo.ventas_pendientes" [ngValue]="p.venta_id">{{ p.numero }} (S/ {{ p.saldo | number:'1.2-2' }})</option>
                </select>
              </label>
              <label>Notas <input [(ngModel)]="pago.notas" maxlength="300"></label>
            </div>
            <div class="m-acciones">
              <button class="m-btn m-btn-primario" [disabled]="!pago.monto || pago.monto <= 0 || guardando" (click)="registrarPago()">
                {{ guardando ? 'Registrando…' : 'Registrar abono' }}</button>
              <button class="m-btn m-btn-secundario" (click)="pago.monto = saldo.saldo_pendiente; pago.venta_id = null">Saldar todo</button>
            </div>
          </div>
        </ng-container>
      </ng-container>

      <!-- Pagos -->
      <ng-container *ngIf="pestana === 'pagos'">
        <div *ngIf="pagos.length === 0" class="m-vacio">No hay pagos registrados.</div>
        <table class="m-tabla" *ngIf="pagos.length > 0">
          <thead><tr><th>Fecha</th><th>Venta</th><th>Tipo</th><th>Método</th><th class="m-der">Monto</th><th>Usuario</th><th>Notas</th></tr></thead>
          <tbody>
            <tr *ngFor="let p of pagos" [class.m-inactivo]="p.venta_estado === 'anulada'">
              <td class="m-nowrap">{{ p.fecha | date:'dd/MM/yy HH:mm' }}</td>
              <td>{{ p.venta_numero }} <small *ngIf="p.venta_estado === 'anulada'">(anulada)</small></td>
              <td>{{ p.tipo === 'inicial' ? 'Pago inicial' : 'Abono' }}</td>
              <td>{{ etiquetaPago(p.metodo_pago) }}</td>
              <td class="m-der">{{ p.monto | number:'1.2-2' }}</td>
              <td>{{ p.usuario || '—' }}</td>
              <td>{{ p.notas }}</td>
            </tr>
          </tbody>
        </table>
      </ng-container>
    </div>
  `,
})
export class ClienteDetalleComponent implements OnChanges {
  private svc = inject(ClientesService);

  @Input({ required: true }) clienteId!: number;
  @Output() editar = new EventEmitter<Cliente>();
  @Output() cambio = new EventEmitter<void>();
  @Output() cerrar = new EventEmitter<void>();

  metodos = METODOS_PAGO;
  cliente: Cliente | null = null;
  historial: HistorialCliente | null = null;
  saldo: SaldoCliente | null = null;
  pagos: PagoCliente[] = [];
  pestana: 'historial' | 'saldo' | 'pagos' = 'historial';
  pago: NuevoPago = this.pagoVacio();
  guardando = false;
  error = '';
  exito = '';

  async ngOnChanges() {
    this.error = ''; this.exito = '';
    this.pestana = 'historial';
    await this.cargar();
  }

  private pagoVacio(): NuevoPago {
    return { monto: 0, metodo_pago: 'efectivo', venta_id: null, notas: '' };
  }

  etiquetaPago(m: string) { return etiquetaMetodoPago(m); }

  async cargar() {
    try {
      const id = this.clienteId;
      [this.cliente, this.historial, this.saldo, this.pagos] = await Promise.all([
        firstValueFrom(this.svc.obtener(id)),
        firstValueFrom(this.svc.historial(id)),
        firstValueFrom(this.svc.saldo(id)),
        firstValueFrom(this.svc.pagos(id)),
      ]);
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar la ficha del cliente.');
    }
  }

  async registrarPago() {
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      const r = await firstValueFrom(this.svc.registrarPago(this.clienteId, {
        ...this.pago, monto: +(+this.pago.monto).toFixed(2),
      }));
      this.exito = `Abono registrado. Saldo restante: S/ ${r.saldo_restante.toFixed(2)}.`;
      this.pago = this.pagoVacio();
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo registrar el abono.');
    } finally {
      this.guardando = false;
    }
  }

  async eliminar() {
    if (!this.cliente || !confirm(`¿Dar de baja a '${this.cliente.nombre}'? Su historial se conserva.`)) return;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.eliminar(this.cliente.id));
      this.exito = 'Cliente dado de baja.';
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo dar de baja al cliente.');
    }
  }

  async reactivar() {
    if (!this.cliente) return;
    try {
      await firstValueFrom(this.svc.reactivar(this.cliente.id));
      this.exito = 'Cliente reactivado.';
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo reactivar al cliente.');
    }
  }
}
