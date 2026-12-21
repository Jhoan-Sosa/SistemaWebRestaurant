import { Component, EventEmitter, Input, OnChanges, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ProveedoresService } from '../../services/proveedores.service';
import { Proveedor, ProveedorFormulario, proveedorVacio } from '../../models/compras.models';
import { mensajeError } from '../../models/metodos-pago';

/** Formulario de registro / edición de un proveedor. */
@Component({
  selector: 'app-proveedor-formulario',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tarjeta">
      <h3>{{ proveedor ? 'Editar proveedor' : 'Registrar proveedor' }}</h3>
      <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
      <div class="m-form">
        <label class="m-ancho">Razón social *
          <input [(ngModel)]="form.razon_social" maxlength="150">
        </label>
        <label>RUC <small>(opcional, 11 dígitos)</small>
          <input [(ngModel)]="form.ruc" maxlength="11" inputmode="numeric">
        </label>
        <label>Persona de contacto
          <input [(ngModel)]="form.contacto" maxlength="120">
        </label>
        <label>Teléfono
          <input type="tel" [(ngModel)]="form.telefono" maxlength="20">
        </label>
        <label>Email
          <input type="email" [(ngModel)]="form.email" maxlength="120">
        </label>
        <label>Días de crédito
          <input type="number" min="0" max="365" step="1" [(ngModel)]="form.dias_credito">
          <small>Plazo por defecto de las compras a crédito.</small>
        </label>
        <label class="m-ancho">Dirección
          <input [(ngModel)]="form.direccion" maxlength="200">
        </label>
        <label class="m-ancho">Notas
          <input [(ngModel)]="form.notas" maxlength="300">
        </label>
      </div>
      <p class="ayuda" style="margin:.8rem 0 0">Obligatorio: razón social y al menos un contacto (teléfono o email).</p>
      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="guardando || !valido" (click)="guardar()">
          {{ guardando ? 'Guardando…' : (proveedor ? 'Guardar cambios' : 'Registrar proveedor') }}</button>
        <button class="m-btn m-btn-secundario" (click)="cancelado.emit()">Cancelar</button>
      </div>
    </div>
  `,
})
export class ProveedorFormularioComponent implements OnChanges {
  private svc = inject(ProveedoresService);

  @Input() proveedor: Proveedor | null = null;
  @Output() guardado  = new EventEmitter<{ id: number; mensaje: string }>();
  @Output() cancelado = new EventEmitter<void>();

  form: ProveedorFormulario = proveedorVacio();
  guardando = false;
  error = '';

  get valido(): boolean {
    return !!this.form.razon_social.trim() && !!(this.form.telefono.trim() || this.form.email.trim());
  }

  ngOnChanges() {
    this.error = '';
    const p = this.proveedor;
    this.form = p
      ? { razon_social: p.razon_social, ruc: p.ruc, contacto: p.contacto, telefono: p.telefono, email: p.email,
          direccion: p.direccion, dias_credito: p.dias_credito, notas: p.notas }
      : proveedorVacio();
  }

  async guardar() {
    this.guardando = true;
    this.error = '';
    const datos = { ...this.form, dias_credito: Math.floor(Number(this.form.dias_credito) || 0) };
    try {
      if (this.proveedor) {
        await firstValueFrom(this.svc.actualizar(this.proveedor.id, datos));
        this.guardado.emit({ id: this.proveedor.id, mensaje: 'Proveedor actualizado.' });
      } else {
        const r = await firstValueFrom(this.svc.crear(datos));
        this.guardado.emit({ id: r.id, mensaje: 'Proveedor registrado.' });
      }
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo guardar el proveedor.');
    } finally {
      this.guardando = false;
    }
  }
}
