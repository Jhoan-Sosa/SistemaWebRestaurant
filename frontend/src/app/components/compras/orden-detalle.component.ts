import { Component, EventEmitter, Input, OnChanges, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ComprasService } from '../../services/compras.service';
import { ETIQUETAS_ESTADO_ORDEN, OrdenCompraDetalle } from '../../models/compras.models';
import { METODOS_PAGO, mensajeError } from '../../models/metodos-pago';

interface LineaRecepcion { producto_id: number; nombre: string; pendiente: number; cantidad: number; costo_unitario: number; }

/**
 * Ficha de una orden de compra y RECEPCIÓN DE MERCANCÍA: lo recibido entra
 * automáticamente al inventario (kardex, motivo 'compra') y, si la orden es a
 * crédito, genera una cuenta por pagar.
 */
@Component({
  selector: 'app-orden-detalle',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tarjeta" *ngIf="orden">
      <div class="m-barra">
        <h3 style="margin:0">Orden {{ orden.numero }}</h3>
        <span class="m-etiqueta" [ngClass]="claseEstado">{{ etiquetas[orden.estado] }}</span>
        <span class="m-espacio"></span>
        <button *ngIf="orden.estado === 'pendiente'" class="m-btn m-btn-secundario m-btn-sm" (click)="editar.emit(orden)">Editar</button>
        <button *ngIf="abierta" class="m-btn m-btn-peligro m-btn-sm" (click)="cancelar()">Cancelar orden</button>
        <button class="m-btn m-btn-secundario m-btn-sm" (click)="cerrar.emit()">✕</button>
      </div>
      <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
      <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

      <p class="ayuda" style="margin:0 0 1rem">
        {{ orden.proveedor }} · Emitida {{ orden.fecha | date:'dd/MM/yy HH:mm' }} por {{ orden.usuario }}
        · {{ orden.condicion_pago === 'credito' ? 'Crédito' : 'Contado' }}
        <span *ngIf="orden.fecha_entrega"> · Entrega {{ orden.fecha_entrega | date:'dd/MM/yy' }}</span>
        <span *ngIf="orden.notas"> · {{ orden.notas }}</span>
        <span *ngIf="orden.estado === 'cancelada'"> · Motivo de cancelación: {{ orden.motivo_cancelacion }}</span>
      </p>

      <table class="m-tabla">
        <thead><tr><th>Producto</th><th class="m-der">Pedido</th><th class="m-der">Recibido</th><th class="m-der">Pendiente</th>
                   <th class="m-der">Costo</th>
                   <th *ngIf="abierta" class="m-der">Recibir ahora</th><th *ngIf="abierta" class="m-der">Costo real</th></tr></thead>
        <tbody>
          <tr *ngFor="let d of orden.detalle; let i = index">
            <td>{{ d.producto_nombre }}</td>
            <td class="m-der">{{ d.cantidad }}</td>
            <td class="m-der">{{ d.cantidad_recibida }}</td>
            <td class="m-der">{{ d.pendiente }}</td>
            <td class="m-der">{{ d.costo_unitario | number:'1.2-2' }}</td>
            <td *ngIf="abierta" class="m-der">
              <input type="number" min="0" [max]="d.pendiente" step="1" [(ngModel)]="recepcion[i].cantidad"
                     [disabled]="d.pendiente === 0" style="width:5rem"></td>
            <td *ngIf="abierta" class="m-der">
              <input type="number" min="0" step="0.01" [(ngModel)]="recepcion[i].costo_unitario"
                     [disabled]="d.pendiente === 0" style="width:6rem"></td>
          </tr>
        </tbody>
      </table>

      <ng-container *ngIf="abierta">
        <div class="m-form" style="margin-top:1rem">
          <label *ngIf="orden.condicion_pago === 'contado'">Método de pago
            <select [(ngModel)]="metodoPago">
              <option *ngFor="let m of metodos" [value]="m.valor">{{ m.etiqueta }}</option>
            </select>
          </label>
          <label *ngIf="orden.condicion_pago === 'credito'">Vencimiento <small>(vacío = según días de crédito)</small>
            <input type="date" [(ngModel)]="vencimiento">
          </label>
          <label class="m-ancho">Notas / guía de remisión
            <input [(ngModel)]="notas" maxlength="300">
          </label>
        </div>
        <div class="m-acciones">
          <button class="m-btn m-btn-secundario" (click)="recibirTodo()">Recibir todo lo pendiente</button>
          <button class="m-btn m-btn-primario" [disabled]="guardando || totalRecepcion === 0" (click)="recibir()">
            {{ guardando ? 'Registrando…' : 'Registrar recepción (S/ ' + (totalRecepcion | number:'1.2-2') + ')' }}</button>
        </div>
      </ng-container>

      <h3 style="font-size:.95rem;margin-top:1.2rem">Recepciones registradas</h3>
      <div *ngIf="orden.recepciones.length === 0" class="ayuda">Aún no se recibió mercancía de esta orden.</div>
      <table class="m-tabla" *ngIf="orden.recepciones.length > 0">
        <thead><tr><th>Compra</th><th>Fecha</th><th class="m-der">Ítems</th><th class="m-der">Total</th><th class="m-der">Saldo</th><th>Usuario</th></tr></thead>
        <tbody>
          <tr *ngFor="let r of orden.recepciones">
            <td>{{ r.numero }}</td><td>{{ r.fecha | date:'dd/MM/yy HH:mm' }}</td><td class="m-der">{{ r.items }}</td>
            <td class="m-der">S/ {{ r.total | number:'1.2-2' }}</td>
            <td class="m-der">S/ {{ (r.saldo ?? 0) | number:'1.2-2' }}</td><td>{{ r.usuario }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class OrdenDetalleComponent implements OnChanges {
  private svc = inject(ComprasService);

  @Input() ordenId!: number;
  @Output() editar  = new EventEmitter<OrdenCompraDetalle>();
  @Output() cerrar  = new EventEmitter<void>();
  @Output() cambio  = new EventEmitter<void>();

  orden: OrdenCompraDetalle | null = null;
  recepcion: LineaRecepcion[] = [];
  metodos = METODOS_PAGO;
  etiquetas = ETIQUETAS_ESTADO_ORDEN;
  metodoPago = 'efectivo';
  vencimiento = '';
  notas = '';
  guardando = false;
  error = '';
  exito = '';

  get abierta(): boolean {
    return this.orden?.estado === 'pendiente' || this.orden?.estado === 'parcial';
  }

  get claseEstado(): string {
    return { pendiente: 'm-aviso', parcial: 'm-aviso', recibida: 'm-ok', cancelada: 'm-neutro' }[this.orden!.estado];
  }

  get totalRecepcion(): number {
    return +this.recepcion.reduce((s, l) => s + (Math.floor(l.cantidad) || 0) * (Number(l.costo_unitario) || 0), 0).toFixed(2);
  }

  ngOnChanges() {
    this.exito = '';
    this.cargar();
  }

  async cargar() {
    this.error = '';
    try {
      this.orden = await firstValueFrom(this.svc.obtenerOrden(this.ordenId));
      this.recepcion = this.orden.detalle.map(d => ({
        producto_id: d.producto_id, nombre: d.producto_nombre, pendiente: d.pendiente,
        cantidad: 0, costo_unitario: d.costo_unitario }));
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar la orden.');
    }
  }

  recibirTodo() {
    this.recepcion.forEach(l => l.cantidad = l.pendiente);
  }

  async recibir() {
    const items = this.recepcion
      .filter(l => Math.floor(l.cantidad) > 0)
      .map(l => ({ producto_id: l.producto_id, cantidad: Math.floor(l.cantidad), costo_unitario: Number(l.costo_unitario) || 0 }));
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      const r = await firstValueFrom(this.svc.recibir(this.ordenId, {
        items, notas: this.notas, metodo_pago: this.metodoPago, fecha_vencimiento: this.vencimiento || null }));
      this.exito = `Recepción ${r.compra.numero} registrada (S/ ${r.compra.total.toFixed(2)}). El stock se actualizó`
        + (r.compra.condicion_pago === 'credito' ? ` y se generó una cuenta por pagar (vence ${r.compra.fecha_vencimiento}).` : '.');
      this.notas = ''; this.vencimiento = '';
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo registrar la recepción.');
    } finally {
      this.guardando = false;
    }
  }

  async cancelar() {
    const motivo = prompt('Motivo de la cancelación:');
    if (!motivo?.trim()) return;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.cancelarOrden(this.ordenId, motivo.trim()));
      this.exito = 'Orden cancelada.';
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cancelar la orden.');
    }
  }
}
