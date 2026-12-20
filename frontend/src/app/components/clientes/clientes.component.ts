import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ClientesService } from '../../services/clientes.service';
import { Cliente } from '../../models/clientes.models';
import { mensajeError } from '../../models/metodos-pago';
import { ClienteFormularioComponent } from './cliente-formulario.component';
import { ClienteDetalleComponent } from './cliente-detalle.component';

/** RF-07: contenedor del módulo Clientes (listado, búsqueda, formulario y ficha). */
@Component({
  selector: 'app-clientes',
  standalone: true,
  imports: [CommonModule, FormsModule, ClienteFormularioComponent, ClienteDetalleComponent],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-resumen">
      <div class="m-dato"><span>Clientes activos</span><strong>{{ activos }}</strong></div>
      <div class="m-dato"><span>Con deuda</span><strong>{{ conDeuda }}</strong></div>
      <div class="m-dato" [class.m-deuda]="porCobrar > 0"><span>Total por cobrar</span>
        <strong>S/ {{ porCobrar | number:'1.2-2' }}</strong></div>
    </div>

    <app-cliente-formulario *ngIf="editando !== undefined" [cliente]="editando"
      (guardado)="alGuardar($event)" (cancelado)="editando = undefined" />

    <app-cliente-detalle *ngIf="seleccionado !== null && editando === undefined" [clienteId]="seleccionado"
      (editar)="editando = $event" (cambio)="cargar()" (cerrar)="seleccionado = null" />

    <div class="m-barra">
      <input placeholder="Buscar por nombre, documento, teléfono o email" [(ngModel)]="buscar"
             (keyup.enter)="cargar()" style="min-width:280px">
      <label class="m-check"><input type="checkbox" [(ngModel)]="conSaldo" (ngModelChange)="cargar()"> Sólo con saldo pendiente</label>
      <label class="m-check"><input type="checkbox" [(ngModel)]="inactivos" (ngModelChange)="cargar()"> Ver dados de baja</label>
      <button class="m-btn m-btn-secundario" (click)="cargar()">Buscar</button>
      <span class="m-espacio"></span>
      <button class="m-btn m-btn-primario" (click)="editando = null; exito = ''">+ Nuevo cliente</button>
    </div>

    <div *ngIf="cargando" class="m-vacio">Cargando clientes…</div>
    <div *ngIf="!cargando && clientes.length === 0" class="m-vacio">No hay clientes para mostrar.</div>

    <div class="m-tabla-envoltura" *ngIf="!cargando && clientes.length > 0">
      <table class="m-tabla">
        <thead><tr><th>Nombre</th><th>Documento</th><th>Teléfono</th><th>Email</th>
                   <th class="m-der">Compras</th><th class="m-der">Saldo pendiente</th></tr></thead>
        <tbody>
          <tr *ngFor="let c of clientes" class="m-clic" (click)="seleccionar(c)"
              [class.m-inactivo]="!c.activo" [class.m-seleccionado]="c.id === seleccionado">
            <td>{{ c.nombre }}</td>
            <td>{{ c.tipo_documento === 'NINGUNO' ? '—' : c.tipo_documento + ' ' + c.numero_documento }}</td>
            <td>{{ c.telefono || '—' }}</td>
            <td>{{ c.email || '—' }}</td>
            <td class="m-der">{{ c.compras }}</td>
            <td class="m-der">
              <span *ngIf="c.saldo_pendiente > 0" class="m-etiqueta m-alerta">S/ {{ c.saldo_pendiente | number:'1.2-2' }}</span>
              <span *ngIf="c.saldo_pendiente <= 0">—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class ClientesComponent implements OnInit {
  private svc = inject(ClientesService);

  clientes: Cliente[] = [];
  seleccionado: number | null = null;
  /** undefined = formulario cerrado, null = nuevo, objeto = edición */
  editando: Cliente | null | undefined = undefined;

  buscar = '';
  conSaldo = false;
  inactivos = false;
  cargando = false;
  error = '';
  exito = '';

  get activos()   { return this.clientes.filter(c => c.activo).length; }
  get conDeuda()  { return this.clientes.filter(c => c.saldo_pendiente > 0).length; }
  get porCobrar() { return this.clientes.reduce((s, c) => s + c.saldo_pendiente, 0); }

  async ngOnInit() { await this.cargar(); }

  async cargar() {
    this.cargando = true;
    try {
      this.clientes = await firstValueFrom(this.svc.listar({
        buscar: this.buscar.trim(), con_saldo: this.conSaldo, inactivos: this.inactivos,
      }));
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar el listado de clientes.');
    } finally {
      this.cargando = false;
    }
  }

  seleccionar(c: Cliente) {
    this.editando = undefined;
    this.exito = '';
    this.seleccionado = this.seleccionado === c.id ? null : c.id;
  }

  async alGuardar(evento: { id: number; mensaje: string }) {
    this.editando = undefined;
    this.exito = evento.mensaje;
    this.seleccionado = evento.id;
    await this.cargar();
  }
}
