import { Component, EventEmitter, Input, OnChanges, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ProductosService } from '../../services/productos.service';
import { Categoria, ProductoFormulario, ProductoInventario } from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';

/** Formulario de alta / edición de un producto. Responsabilidad: capturar y enviar los datos. */
@Component({
  selector: 'app-producto-formulario',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tarjeta">
      <h3>{{ producto ? 'Editar producto · ' + producto.codigo : 'Nuevo producto' }}</h3>
      <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>

      <div class="m-form">
        <label>Nombre *
          <input [(ngModel)]="form.nombre" maxlength="120" required>
        </label>
        <label>Código <small>(vacío = automático)</small>
          <input [(ngModel)]="form.codigo" maxlength="30">
        </label>
        <label>Categoría *
          <select [(ngModel)]="form.categoria">
            <option *ngFor="let c of categorias" [value]="c.nombre">{{ c.nombre }}</option>
          </select>
        </label>
        <label>Precio (S/) *
          <input type="number" [(ngModel)]="form.precio_unitario" min="0.01" step="0.01">
        </label>
        <label>{{ producto ? 'Stock actual' : 'Stock inicial' }}
          <input type="number" [(ngModel)]="form.stock" min="0" step="1">
          <small *ngIf="producto">Si lo cambias se registra un ajuste en movimientos.</small>
        </label>
        <label>Stock mínimo <small>(vacío = umbral global)</small>
          <input type="number" [(ngModel)]="form.stock_minimo" min="0" step="1">
        </label>
        <label class="m-ancho">Descripción
          <input [(ngModel)]="form.descripcion" maxlength="500">
        </label>
      </div>

      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="guardando || !valido" (click)="guardar()">
          {{ guardando ? 'Guardando…' : (producto ? 'Guardar cambios' : 'Crear producto') }}
        </button>
        <button class="m-btn m-btn-secundario" (click)="cancelado.emit()">Cancelar</button>
      </div>
    </div>
  `,
})
export class ProductoFormularioComponent implements OnChanges {
  private svc = inject(ProductosService);

  @Input() producto: ProductoInventario | null = null;
  @Input() categorias: Categoria[] = [];
  @Output() guardado  = new EventEmitter<string>();
  @Output() cancelado = new EventEmitter<void>();

  form: ProductoFormulario = this.vacio();
  guardando = false;
  error = '';

  get valido(): boolean {
    return !!this.form.nombre?.trim() && !!this.form.categoria && this.form.precio_unitario > 0
      && this.form.stock >= 0;
  }

  ngOnChanges() {
    this.error = '';
    const p = this.producto;
    this.form = p
      ? { codigo: p.codigo, nombre: p.nombre, descripcion: p.descripcion, precio_unitario: p.precio_unitario,
          stock: p.stock, categoria: p.categoria, stock_minimo: p.stock_minimo }
      : this.vacio();
  }

  private vacio(): ProductoFormulario {
    return { codigo: '', nombre: '', descripcion: '', precio_unitario: 0, stock: 0,
             categoria: 'general', stock_minimo: null };
  }

  async guardar() {
    this.guardando = true;
    this.error = '';
    const datos: ProductoFormulario = {
      ...this.form,
      stock_minimo: this.form.stock_minimo === null || (this.form.stock_minimo as any) === '' ? null : this.form.stock_minimo,
    };
    try {
      if (this.producto) {
        if (!datos.codigo) delete datos.codigo;
        // Sólo se envía el stock si el usuario lo cambió: así una venta hecha
        // mientras el formulario estaba abierto no se "deshace" con un ajuste.
        const cambios: Partial<ProductoFormulario> = { ...datos };
        if (datos.stock === this.producto.stock) delete cambios.stock;
        await firstValueFrom(this.svc.actualizar(this.producto.id, cambios));
        this.guardado.emit(`Producto '${datos.nombre}' actualizado.`);
      } else {
        if (!datos.codigo) delete datos.codigo;
        const r = await firstValueFrom(this.svc.crear(datos));
        this.guardado.emit(`Producto '${datos.nombre}' creado con código ${r.codigo}.`);
      }
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo guardar el producto.');
    } finally {
      this.guardando = false;
    }
  }
}
