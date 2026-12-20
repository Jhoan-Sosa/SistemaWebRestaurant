import { Component, EventEmitter, OnInit, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ComprasService } from '../../services/compras.service';
import { ProductosService } from '../../services/productos.service';
import { Compra, ProductoInventario } from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';

interface ItemCompra { producto_id: number; nombre: string; cantidad: number; costo_unitario: number; }

/** Registro de compras: cada ítem genera una entrada automática de stock. */
@Component({
  selector: 'app-inventario-compras',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-tarjeta">
      <h3>Registrar compra (entrada de mercadería)</h3>
      <div class="m-form">
        <label>Proveedor
          <input [(ngModel)]="proveedor" maxlength="120">
        </label>
        <label>Notas
          <input [(ngModel)]="notas" maxlength="300">
        </label>
      </div>

      <div class="m-form" style="margin-top:.8rem">
        <label>Producto
          <select [(ngModel)]="actual.producto_id">
            <option [ngValue]="0">— Selecciona —</option>
            <option *ngFor="let p of productos" [ngValue]="p.id">{{ p.nombre }} (stock {{ p.stock }})</option>
          </select>
        </label>
        <label>Cantidad
          <input type="number" min="1" step="1" [(ngModel)]="actual.cantidad">
        </label>
        <label>Costo unitario (S/)
          <input type="number" min="0" step="0.01" [(ngModel)]="actual.costo_unitario">
        </label>
      </div>
      <div class="m-acciones">
        <button class="m-btn m-btn-secundario" [disabled]="!actual.producto_id || actual.cantidad < 1" (click)="agregar()">
          + Agregar ítem</button>
      </div>

      <table class="m-tabla" *ngIf="items.length > 0" style="margin-top:1rem">
        <thead><tr><th>Producto</th><th class="m-der">Cantidad</th><th class="m-der">Costo unit.</th>
                   <th class="m-der">Subtotal</th><th></th></tr></thead>
        <tbody>
          <tr *ngFor="let it of items; let i = index">
            <td>{{ it.nombre }}</td>
            <td class="m-der">{{ it.cantidad }}</td>
            <td class="m-der">{{ it.costo_unitario | number:'1.2-2' }}</td>
            <td class="m-der">{{ it.cantidad * it.costo_unitario | number:'1.2-2' }}</td>
            <td><button class="m-btn m-btn-peligro m-btn-sm" (click)="items.splice(i, 1)">✕</button></td>
          </tr>
          <tr><td colspan="3" class="m-der"><strong>Total</strong></td>
              <td class="m-der"><strong>S/ {{ total | number:'1.2-2' }}</strong></td><td></td></tr>
        </tbody>
      </table>

      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="items.length === 0 || guardando" (click)="registrar()">
          {{ guardando ? 'Registrando…' : 'Registrar compra' }}</button>
      </div>
    </div>

    <h3 style="font-size:1rem;margin-bottom:.6rem">Compras recientes</h3>
    <div *ngIf="compras.length === 0" class="m-vacio">Aún no hay compras registradas.</div>
    <table class="m-tabla" *ngIf="compras.length > 0">
      <thead><tr><th>Número</th><th>Fecha</th><th>Proveedor</th><th class="m-der">Ítems</th>
                 <th class="m-der">Total (S/)</th><th>Usuario</th></tr></thead>
      <tbody>
        <tr *ngFor="let c of compras">
          <td>{{ c.numero }}</td>
          <td>{{ c.fecha | date:'dd/MM/yy HH:mm' }}</td>
          <td>{{ c.proveedor || '—' }}</td>
          <td class="m-der">{{ c.items }}</td>
          <td class="m-der">{{ c.total | number:'1.2-2' }}</td>
          <td>{{ c.usuario }}</td>
        </tr>
      </tbody>
    </table>
  `,
})
export class InventarioComprasComponent implements OnInit {
  private svc = inject(ComprasService);
  private productosSvc = inject(ProductosService);

  @Output() cambio = new EventEmitter<void>();

  productos: ProductoInventario[] = [];
  compras: Compra[] = [];
  items: ItemCompra[] = [];
  actual = { producto_id: 0, cantidad: 1, costo_unitario: 0 };
  proveedor = '';
  notas = '';
  guardando = false;
  error = '';
  exito = '';

  get total(): number {
    return +this.items.reduce((s, it) => s + it.cantidad * it.costo_unitario, 0).toFixed(2);
  }

  async ngOnInit() {
    await Promise.all([this.cargarProductos(), this.cargarCompras()]);
  }

  async cargarProductos() {
    try { this.productos = await firstValueFrom(this.productosSvc.listar()); } catch { /* vacío */ }
  }

  async cargarCompras() {
    try { this.compras = await firstValueFrom(this.svc.listar()); } catch { /* vacío */ }
  }

  agregar() {
    const p = this.productos.find(x => x.id === this.actual.producto_id);
    if (!p) return;
    const existente = this.items.find(i => i.producto_id === p.id);
    if (existente) {
      existente.cantidad += Math.floor(this.actual.cantidad);
    } else {
      this.items.push({ producto_id: p.id, nombre: p.nombre,
                        cantidad: Math.floor(this.actual.cantidad), costo_unitario: this.actual.costo_unitario || 0 });
    }
    this.actual = { producto_id: 0, cantidad: 1, costo_unitario: 0 };
  }

  async registrar() {
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      const r = await firstValueFrom(this.svc.crear({
        proveedor: this.proveedor, notas: this.notas,
        items: this.items.map(i => ({ producto_id: i.producto_id, cantidad: i.cantidad, costo_unitario: i.costo_unitario })),
      }));
      this.exito = `Compra ${r.compra.numero} registrada (S/ ${r.compra.total.toFixed(2)}). El stock se actualizó.`;
      this.items = []; this.proveedor = ''; this.notas = '';
      await Promise.all([this.cargarProductos(), this.cargarCompras()]);
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo registrar la compra.');
    } finally {
      this.guardando = false;
    }
  }
}
