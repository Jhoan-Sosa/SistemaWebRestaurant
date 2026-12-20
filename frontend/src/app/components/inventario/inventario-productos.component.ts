import { Component, EventEmitter, OnInit, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ProductosService } from '../../services/productos.service';
import { Categoria, ProductoInventario } from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';
import { ProductoFormularioComponent } from './producto-formulario.component';

/** Listado de productos con filtros, alta, edición, baja y reactivación. */
@Component({
  selector: 'app-inventario-productos',
  standalone: true,
  imports: [CommonModule, FormsModule, ProductoFormularioComponent],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <app-producto-formulario *ngIf="editando !== undefined"
      [producto]="editando" [categorias]="categorias"
      (guardado)="alGuardar($event)" (cancelado)="editando = undefined" />

    <div class="m-barra">
      <input placeholder="Buscar por nombre o código" [(ngModel)]="buscar" (keyup.enter)="cargar()">
      <select [(ngModel)]="categoria" (ngModelChange)="cargar()">
        <option value="">Todas las categorías</option>
        <option *ngFor="let c of categorias" [value]="c.nombre">{{ c.nombre }}</option>
      </select>
      <label class="m-check"><input type="checkbox" [(ngModel)]="soloStockBajo" (ngModelChange)="cargar()"> Sólo stock bajo</label>
      <label class="m-check"><input type="checkbox" [(ngModel)]="inactivos" (ngModelChange)="cargar()"> Ver dados de baja</label>
      <button class="m-btn m-btn-secundario" (click)="cargar()">Buscar</button>
      <span class="m-espacio"></span>
      <button class="m-btn m-btn-primario" (click)="nuevo()">+ Nuevo producto</button>
    </div>

    <div *ngIf="cargando" class="m-vacio">Cargando productos…</div>
    <div *ngIf="!cargando && productos.length === 0" class="m-vacio">No hay productos para mostrar.</div>

    <div class="m-tabla-envoltura" *ngIf="!cargando && productos.length > 0">
      <table class="m-tabla">
        <thead>
          <tr><th>Código</th><th>Nombre</th><th>Categoría</th><th class="m-der">Precio (S/)</th>
              <th class="m-der">Stock</th><th class="m-der">Mínimo</th><th>Estado</th><th></th></tr>
        </thead>
        <tbody>
          <tr *ngFor="let p of productos" [class.m-inactivo]="!p.activo">
            <td>{{ p.codigo }}</td>
            <td>{{ p.nombre }}</td>
            <td>{{ p.categoria }}</td>
            <td class="m-der">{{ p.precio_unitario | number:'1.2-2' }}</td>
            <td class="m-der">{{ p.stock }}</td>
            <td class="m-der">{{ p.umbral }}<span *ngIf="p.stock_minimo === null" title="Umbral global"> *</span></td>
            <td>
              <span *ngIf="!p.activo" class="m-etiqueta m-neutro">De baja</span>
              <span *ngIf="p.activo && p.stock_bajo" class="m-etiqueta m-alerta">Stock bajo</span>
              <span *ngIf="p.activo && !p.stock_bajo" class="m-etiqueta m-ok">OK</span>
            </td>
            <td class="m-nowrap">
              <ng-container *ngIf="p.activo">
                <button class="m-btn m-btn-secundario m-btn-sm" (click)="editar(p)">Editar</button>
                <button class="m-btn m-btn-secundario m-btn-sm" (click)="verMovimientos.emit(p.id)">Movimientos</button>
                <button class="m-btn m-btn-peligro m-btn-sm" (click)="eliminar(p)">Eliminar</button>
              </ng-container>
              <button *ngIf="!p.activo" class="m-btn m-btn-secundario m-btn-sm" (click)="reactivar(p)">Reactivar</button>
            </td>
          </tr>
        </tbody>
      </table>
      <p class="ayuda" style="margin-top:.6rem">* usa el umbral global de stock bajo.</p>
    </div>
  `,
})
export class InventarioProductosComponent implements OnInit {
  private svc = inject(ProductosService);

  @Output() cambio = new EventEmitter<void>();
  @Output() verMovimientos = new EventEmitter<number>();

  productos: ProductoInventario[] = [];
  categorias: Categoria[] = [];
  /** undefined = formulario cerrado, null = nuevo, objeto = edición */
  editando: ProductoInventario | null | undefined = undefined;

  buscar = '';
  categoria = '';
  inactivos = false;
  soloStockBajo = false;
  cargando = false;
  error = '';
  exito = '';

  async ngOnInit() {
    await Promise.all([this.cargar(), this.cargarCategorias()]);
  }

  async cargar() {
    this.cargando = true;
    try {
      this.productos = await firstValueFrom(this.svc.listar({
        buscar: this.buscar.trim(), categoria: this.categoria,
        inactivos: this.inactivos, stock_bajo: this.soloStockBajo,
      }));
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar el listado de productos.');
    } finally {
      this.cargando = false;
    }
  }

  async cargarCategorias() {
    try { this.categorias = await firstValueFrom(this.svc.listarCategorias()); } catch { /* sin categorías */ }
  }

  nuevo()  { this.limpiarMensajes(); this.editando = null; }
  editar(p: ProductoInventario) { this.limpiarMensajes(); this.editando = p; }

  async alGuardar(mensaje: string) {
    this.editando = undefined;
    this.exito = mensaje;
    await this.cargar();
    this.cambio.emit();
  }

  async eliminar(p: ProductoInventario) {
    if (!confirm(`¿Dar de baja '${p.nombre}'?\nDejará de aparecer en el catálogo y en ventas; su historial se conserva.`)) return;
    this.limpiarMensajes();
    try {
      await firstValueFrom(this.svc.eliminar(p.id));
      this.exito = `Producto '${p.nombre}' dado de baja.`;
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo eliminar el producto.');
    }
  }

  async reactivar(p: ProductoInventario) {
    this.limpiarMensajes();
    try {
      await firstValueFrom(this.svc.reactivar(p.id));
      this.exito = `Producto '${p.nombre}' reactivado.`;
      await this.cargar();
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo reactivar el producto.');
    }
  }

  private limpiarMensajes() { this.error = ''; this.exito = ''; }
}
