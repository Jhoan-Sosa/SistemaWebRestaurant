import { Component, Input, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ComprasService } from '../../services/compras.service';
import { ETIQUETAS_ESTADO_ORDEN, OrdenCompra, OrdenCompraDetalle } from '../../models/compras.models';
import { mensajeError } from '../../models/metodos-pago';
import { OrdenFormularioComponent } from './orden-formulario.component';
import { OrdenDetalleComponent } from './orden-detalle.component';

/**
 * Órdenes de compra. Con soloRecepcion=true muestra sólo las órdenes abiertas
 * (pendientes o parciales) para registrar la recepción de mercancía.
 */
@Component({
  selector: 'app-compras-ordenes',
  standalone: true,
  imports: [CommonModule, FormsModule, OrdenFormularioComponent, OrdenDetalleComponent],
  template: `
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>

    <app-orden-formulario *ngIf="formulario" [orden]="editando"
      (guardado)="alGuardar($event)" (cancelado)="formulario = false" />

    <div class="m-barra">
      <ng-container *ngIf="!soloRecepcion">
        <select [(ngModel)]="estado" (change)="cargar()">
          <option value="">Todos los estados</option>
          <option value="abiertas">Abiertas</option>
          <option *ngFor="let e of estados" [value]="e">{{ etiquetas[e] }}</option>
        </select>
      </ng-container>
      <span *ngIf="soloRecepcion" class="ayuda">Órdenes pendientes de recibir. Selecciona una para registrar la mercancía que llegó.</span>
      <span class="m-espacio"></span>
      <button *ngIf="!soloRecepcion" class="m-btn m-btn-primario" (click)="nueva()">+ Nueva orden</button>
    </div>

    <app-orden-detalle *ngIf="seleccionada && !formulario" [ordenId]="seleccionada"
      (cerrar)="seleccionada = null" (editar)="editar($event)" (cambio)="cargar()" />

    <div *ngIf="ordenes.length === 0" class="m-vacio">
      {{ soloRecepcion ? 'No hay órdenes pendientes de recibir.' : 'No hay órdenes de compra.' }}</div>
    <div class="m-tabla-envoltura" *ngIf="ordenes.length > 0">
      <table class="m-tabla">
        <thead><tr><th>Número</th><th>Fecha</th><th>Proveedor</th><th>Entrega</th><th>Condición</th>
                   <th class="m-der">Recibido</th><th class="m-der">Total</th><th>Estado</th></tr></thead>
        <tbody>
          <tr *ngFor="let o of ordenes" class="m-clic" (click)="seleccionada = o.id; formulario = false"
              [class.m-seleccionado]="o.id === seleccionada" [class.m-inactivo]="o.estado === 'cancelada'">
            <td>{{ o.numero }}</td>
            <td>{{ o.fecha | date:'dd/MM/yy' }}</td>
            <td>{{ o.proveedor }}</td>
            <td>{{ o.fecha_entrega ? (o.fecha_entrega | date:'dd/MM/yy') : '—' }}</td>
            <td>{{ o.condicion_pago === 'credito' ? 'Crédito' : 'Contado' }}</td>
            <td class="m-der">{{ o.unidades_recibidas }}/{{ o.unidades }}</td>
            <td class="m-der">S/ {{ o.total | number:'1.2-2' }}</td>
            <td><span class="m-etiqueta" [ngClass]="clase(o)">{{ etiquetas[o.estado] }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class ComprasOrdenesComponent implements OnInit {
  private svc = inject(ComprasService);

  @Input() soloRecepcion = false;

  ordenes: OrdenCompra[] = [];
  estados = Object.keys(ETIQUETAS_ESTADO_ORDEN) as (keyof typeof ETIQUETAS_ESTADO_ORDEN)[];
  etiquetas = ETIQUETAS_ESTADO_ORDEN;
  estado = '';
  seleccionada: number | null = null;
  editando: OrdenCompraDetalle | null = null;
  formulario = false;
  error = '';
  exito = '';

  ngOnInit() { this.cargar(); }

  clase(o: OrdenCompra): string {
    return { pendiente: 'm-aviso', parcial: 'm-aviso', recibida: 'm-ok', cancelada: 'm-neutro' }[o.estado];
  }

  async cargar() {
    try {
      this.ordenes = await firstValueFrom(this.svc.listarOrdenes({ estado: this.soloRecepcion ? 'abiertas' : this.estado }));
    } catch (e) {
      this.error = mensajeError(e, 'No se pudieron cargar las órdenes.');
    }
  }

  nueva() { this.editando = null; this.formulario = true; this.exito = ''; }
  editar(o: OrdenCompraDetalle) { this.editando = o; this.formulario = true; this.exito = ''; }

  async alGuardar(ev: { id: number; mensaje: string }) {
    this.formulario = false;
    this.exito = ev.mensaje;
    this.seleccionada = ev.id;
    await this.cargar();
  }
}
