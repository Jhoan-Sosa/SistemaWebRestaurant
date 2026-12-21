import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ProveedoresService } from '../../services/proveedores.service';
import { ETIQUETAS_ESTADO_ORDEN, HistorialProveedor, Proveedor } from '../../models/compras.models';
import { mensajeError } from '../../models/metodos-pago';
import { ProveedorFormularioComponent } from './proveedor-formulario.component';

/** Registro de proveedores: listado, búsqueda, alta/edición, baja lógica y ficha con historial. */
@Component({
  selector: 'app-compras-proveedores',
  standalone: true,
  imports: [CommonModule, FormsModule, ProveedorFormularioComponent],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <app-proveedor-formulario *ngIf="formulario" [proveedor]="editando"
      (guardado)="alGuardar($event)" (cancelado)="formulario = false" />

    <div class="m-barra">
      <input placeholder="Buscar por razón social, RUC o contacto" [(ngModel)]="buscar" (keyup.enter)="cargar()" style="min-width:260px">
      <label class="m-check"><input type="checkbox" [(ngModel)]="conSaldo" (change)="cargar()"> Con deuda</label>
      <label class="m-check"><input type="checkbox" [(ngModel)]="inactivos" (change)="cargar()"> Ver dados de baja</label>
      <span class="m-espacio"></span>
      <button class="m-btn m-btn-primario" (click)="nuevo()">+ Nuevo proveedor</button>
    </div>

    <div class="m-columnas">
      <div>
        <div *ngIf="proveedores.length === 0" class="m-vacio">No hay proveedores registrados.</div>
        <div class="m-tabla-envoltura" *ngIf="proveedores.length > 0">
          <table class="m-tabla">
            <thead><tr><th>Razón social</th><th>RUC</th><th>Contacto</th><th class="m-der">Crédito</th>
                       <th class="m-der">Por pagar</th><th class="m-der">OC abiertas</th></tr></thead>
            <tbody>
              <tr *ngFor="let p of proveedores" class="m-clic" (click)="ver(p)"
                  [class.m-inactivo]="!p.activo" [class.m-seleccionado]="p.id === seleccionado?.id">
                <td>{{ p.razon_social }}</td>
                <td>{{ p.ruc || '—' }}</td>
                <td>{{ p.contacto || p.telefono || p.email }}</td>
                <td class="m-der">{{ p.dias_credito }} d</td>
                <td class="m-der"><span [class.m-salida]="p.saldo_por_pagar > 0">S/ {{ p.saldo_por_pagar | number:'1.2-2' }}</span></td>
                <td class="m-der">{{ p.ordenes_abiertas }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div class="m-tarjeta" *ngIf="seleccionado">
        <div class="m-barra">
          <h3 style="margin:0">{{ seleccionado.razon_social }}</h3>
          <span *ngIf="!seleccionado.activo" class="m-etiqueta m-neutro">De baja</span>
          <span class="m-espacio"></span>
          <button *ngIf="seleccionado.activo" class="m-btn m-btn-secundario m-btn-sm" (click)="editar(seleccionado)">Editar</button>
          <button *ngIf="seleccionado.activo" class="m-btn m-btn-peligro m-btn-sm" (click)="baja(seleccionado)">Dar de baja</button>
          <button *ngIf="!seleccionado.activo" class="m-btn m-btn-secundario m-btn-sm" (click)="reactivar(seleccionado)">Reactivar</button>
          <button class="m-btn m-btn-secundario m-btn-sm" (click)="seleccionado = null">✕</button>
        </div>
        <p class="ayuda" style="margin:0 0 1rem">
          <span *ngIf="seleccionado.ruc">RUC {{ seleccionado.ruc }} · </span>
          <span *ngIf="seleccionado.telefono">☎ {{ seleccionado.telefono }} · </span>
          <span *ngIf="seleccionado.email">✉ {{ seleccionado.email }} · </span>
          <span *ngIf="seleccionado.direccion">{{ seleccionado.direccion }}</span>
        </p>
        <div class="m-resumen" *ngIf="seleccionado.resumen">
          <div class="m-dato"><span>Compras</span><strong>{{ seleccionado.resumen.compras }}</strong></div>
          <div class="m-dato"><span>Total comprado</span><strong>S/ {{ seleccionado.resumen.total_comprado | number:'1.2-2' }}</strong></div>
          <div class="m-dato" [class.m-deuda]="seleccionado.saldo_por_pagar > 0"><span>Por pagar</span>
            <strong>S/ {{ seleccionado.saldo_por_pagar | number:'1.2-2' }}</strong></div>
        </div>
        <ng-container *ngIf="historial">
          <h3 style="font-size:.95rem">Órdenes de compra</h3>
          <div *ngIf="historial.ordenes.length === 0" class="ayuda">Sin órdenes.</div>
          <table class="m-tabla" *ngIf="historial.ordenes.length > 0">
            <tbody>
              <tr *ngFor="let o of historial.ordenes">
                <td>{{ o.numero }}</td><td>{{ o.fecha | date:'dd/MM/yy' }}</td>
                <td>{{ etiquetasEstado[o.estado] }}</td><td class="m-der">S/ {{ o.total | number:'1.2-2' }}</td>
              </tr>
            </tbody>
          </table>
          <h3 style="font-size:.95rem;margin-top:1rem">Compras / recepciones</h3>
          <div *ngIf="historial.compras.length === 0" class="ayuda">Sin compras.</div>
          <table class="m-tabla" *ngIf="historial.compras.length > 0">
            <tbody>
              <tr *ngFor="let c of historial.compras">
                <td>{{ c.numero }}</td><td>{{ c.fecha | date:'dd/MM/yy' }}</td>
                <td>{{ c.condicion_pago === 'credito' ? 'Crédito' : 'Contado' }}</td>
                <td class="m-der">S/ {{ c.total | number:'1.2-2' }}</td>
              </tr>
            </tbody>
          </table>
        </ng-container>
      </div>
    </div>
  `,
})
export class ComprasProveedoresComponent implements OnInit {
  private svc = inject(ProveedoresService);

  proveedores: Proveedor[] = [];
  seleccionado: Proveedor | null = null;
  historial: HistorialProveedor | null = null;
  editando: Proveedor | null = null;
  formulario = false;
  buscar = '';
  conSaldo = false;
  inactivos = false;
  error = '';
  exito = '';
  etiquetasEstado = ETIQUETAS_ESTADO_ORDEN;

  ngOnInit() { this.cargar(); }

  async cargar() {
    try {
      this.proveedores = await firstValueFrom(this.svc.listar(
        { buscar: this.buscar.trim(), con_saldo: this.conSaldo, inactivos: this.inactivos }));
    } catch (e) {
      this.error = mensajeError(e, 'No se pudieron cargar los proveedores.');
    }
  }

  nuevo() { this.editando = null; this.formulario = true; this.exito = ''; }
  editar(p: Proveedor) { this.editando = p; this.formulario = true; this.exito = ''; }

  async ver(p: Proveedor) {
    this.error = '';
    try {
      const [prov, hist] = await Promise.all([firstValueFrom(this.svc.obtener(p.id)), firstValueFrom(this.svc.historial(p.id))]);
      this.seleccionado = prov;
      this.historial = hist;
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar el proveedor.');
    }
  }

  async alGuardar(ev: { id: number; mensaje: string }) {
    this.formulario = false;
    this.exito = ev.mensaje;
    await this.cargar();
    await this.ver({ id: ev.id } as Proveedor);
  }

  async baja(p: Proveedor) {
    if (!confirm(`¿Dar de baja a "${p.razon_social}"? Su historial se conserva.`)) return;
    await this.accion(() => firstValueFrom(this.svc.eliminar(p.id)), 'Proveedor dado de baja.', p.id);
  }

  async reactivar(p: Proveedor) {
    await this.accion(() => firstValueFrom(this.svc.reactivar(p.id)), 'Proveedor reactivado.', p.id);
  }

  private async accion(fn: () => Promise<unknown>, mensaje: string, id: number) {
    this.error = ''; this.exito = '';
    try {
      await fn();
      this.exito = mensaje;
      await this.cargar();
      await this.ver({ id } as Proveedor);
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo completar la operación.');
    }
  }
}
