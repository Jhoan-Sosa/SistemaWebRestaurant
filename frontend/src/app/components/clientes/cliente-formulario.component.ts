import { Component, EventEmitter, Input, OnChanges, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ClientesService } from '../../services/clientes.service';
import { Cliente, ClienteFormulario, TIPOS_DOCUMENTO, clienteVacio } from '../../models/clientes.models';
import { mensajeError } from '../../models/metodos-pago';

/** RF-07: formulario de registro / edición de un cliente con sus datos de contacto. */
@Component({
  selector: 'app-cliente-formulario',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tarjeta">
      <h3>{{ cliente ? 'Editar cliente' : 'Registrar cliente' }}</h3>
      <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>

      <div class="m-form">
        <label class="m-ancho">Nombre o razón social *
          <input [(ngModel)]="form.nombre" maxlength="120">
        </label>
        <label>Tipo de documento
          <select [(ngModel)]="form.tipo_documento">
            <option *ngFor="let t of tipos" [value]="t">{{ t === 'NINGUNO' ? 'Sin documento' : t }}</option>
          </select>
        </label>
        <label>Número de documento
          <input [(ngModel)]="form.numero_documento" [disabled]="form.tipo_documento === 'NINGUNO'" maxlength="12">
        </label>
        <label>Teléfono
          <input type="tel" [(ngModel)]="form.telefono" maxlength="20" placeholder="987 654 321">
        </label>
        <label>Email
          <input type="email" [(ngModel)]="form.email" maxlength="120">
        </label>
        <label class="m-ancho">Dirección
          <input [(ngModel)]="form.direccion" maxlength="200">
        </label>
        <label class="m-ancho">Notas
          <input [(ngModel)]="form.notas" maxlength="300">
        </label>
      </div>
      <p class="ayuda" style="margin:.8rem 0 0">Obligatorio: nombre y al menos un contacto (teléfono o email).</p>

      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="guardando || !valido" (click)="guardar()">
          {{ guardando ? 'Guardando…' : (cliente ? 'Guardar cambios' : 'Registrar cliente') }}
        </button>
        <button class="m-btn m-btn-secundario" (click)="cancelado.emit()">Cancelar</button>
      </div>
    </div>
  `,
})
export class ClienteFormularioComponent implements OnChanges {
  private svc = inject(ClientesService);

  @Input() cliente: Cliente | null = null;
  @Output() guardado  = new EventEmitter<{ id: number; mensaje: string }>();
  @Output() cancelado = new EventEmitter<void>();

  tipos = TIPOS_DOCUMENTO;
  form: ClienteFormulario = clienteVacio();
  guardando = false;
  error = '';

  get valido(): boolean {
    return !!this.form.nombre.trim() && !!(this.form.telefono.trim() || this.form.email.trim());
  }

  ngOnChanges() {
    this.error = '';
    const c = this.cliente;
    this.form = c
      ? { nombre: c.nombre, tipo_documento: c.tipo_documento, numero_documento: c.numero_documento,
          telefono: c.telefono, email: c.email, direccion: c.direccion, notas: c.notas }
      : clienteVacio();
  }

  async guardar() {
    this.guardando = true;
    this.error = '';
    const datos = { ...this.form };
    if (datos.tipo_documento === 'NINGUNO') datos.numero_documento = '';
    try {
      if (this.cliente) {
        await firstValueFrom(this.svc.actualizar(this.cliente.id, datos));
        this.guardado.emit({ id: this.cliente.id, mensaje: `Cliente '${datos.nombre}' actualizado.` });
      } else {
        const r = await firstValueFrom(this.svc.crear(datos));
        this.guardado.emit({ id: r.id, mensaje: `Cliente '${datos.nombre}' registrado.` });
      }
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo guardar el cliente.');
    } finally {
      this.guardando = false;
    }
  }
}
