import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ProductosService } from '../../services/productos.service';
import { Categoria } from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';

/** Gestión de categorías de productos (crear / eliminar si no están en uso). */
@Component({
  selector: 'app-inventario-categorias',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-tarjeta">
      <h3>Nueva categoría</h3>
      <div class="m-form">
        <label>Nombre * <input [(ngModel)]="nombre" maxlength="60" (keyup.enter)="crear()"></label>
        <label>Descripción <input [(ngModel)]="descripcion" maxlength="200"></label>
      </div>
      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="!nombre.trim()" (click)="crear()">Crear categoría</button>
      </div>
    </div>

    <table class="m-tabla">
      <thead><tr><th>Categoría</th><th>Descripción</th><th class="m-der">Productos activos</th><th></th></tr></thead>
      <tbody>
        <tr *ngFor="let c of categorias">
          <td>{{ c.nombre }}</td>
          <td>{{ c.descripcion }}</td>
          <td class="m-der">{{ c.productos }}</td>
          <td><button class="m-btn m-btn-peligro m-btn-sm" [disabled]="c.productos > 0 || c.nombre === 'general'"
                      (click)="eliminar(c)">Eliminar</button></td>
        </tr>
      </tbody>
    </table>
  `,
})
export class InventarioCategoriasComponent implements OnInit {
  private svc = inject(ProductosService);

  categorias: Categoria[] = [];
  nombre = '';
  descripcion = '';
  error = '';
  exito = '';

  async ngOnInit() { await this.cargar(); }

  async cargar() {
    try { this.categorias = await firstValueFrom(this.svc.listarCategorias()); }
    catch (e) { this.error = mensajeError(e, 'No se pudieron cargar las categorías.'); }
  }

  async crear() {
    if (!this.nombre.trim()) return;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.crearCategoria(this.nombre.trim(), this.descripcion.trim()));
      this.exito = `Categoría '${this.nombre.trim()}' creada.`;
      this.nombre = ''; this.descripcion = '';
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo crear la categoría.');
    }
  }

  async eliminar(c: Categoria) {
    if (!confirm(`¿Eliminar la categoría '${c.nombre}'?`)) return;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.eliminarCategoria(c.id));
      this.exito = `Categoría '${c.nombre}' eliminada.`;
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo eliminar la categoría.');
    }
  }
}
