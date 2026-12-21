import { Component, EventEmitter, Input, OnInit, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ComprasService } from '../../services/compras.service';
import { ProveedoresService } from '../../services/proveedores.service';
import { ProductosService } from '../../services/productos.service';
import { CondicionPago, OrdenCompraDetalle, Proveedor } from '../../models/compras.models';
import { ProductoInventario } from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';

interface Linea { producto_id: number; nombre: string; cantidad: number; costo_unitario: number; }

/** Alta / edición de una orden de compra (proveedor, condición de pago, entrega e ítems). No mueve stock. */
@Component({
  selector: 'app-orden-formulario',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tarjeta">
      <h3>{{ orden ? 'Editar orden ' + orden.numero : 'Nueva orden de compra' }}</h3>
      <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
      <div class="m-form">
        <label>Proveedor *
          <select [(ngModel)]="proveedorId">
            <option [ngValue]="0">— Selecciona —</option>
            <option *ngFor="let p of proveedores" [ngValue]="p.id">{{ p.razon_social }}</option>
          </select>
        </label>
        <label>Condición de pago
          <select [(ngModel)]="condicion">
            <option value="contado">Contado</option>
            <option value="credito">Crédito ({{ diasCredito }} días)</option>
          </select>
        </label>
        <label>Entrega esperada
          <input type="date" [(ngModel)]="fechaEntrega">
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
        <label>Cantidad <input type="number" min="1" step="1" [(ngModel)]="actual.cantidad"></label>
        <label>Costo unitario (S/) <input type="number" min="0" step="0.01" [(ngModel)]="actual.costo_unitario"></label>
      </div>
      <div class="m-acciones">
        <button class="m-btn m-btn-secundario" [disabled]="!actual.producto_id || actual.cantidad < 1" (click)="agregar()">+ Agregar ítem</button>
      </div>

      <table class="m-tabla" *ngIf="lineas.length > 0" style="margin-top:1rem">
        <thead><tr><th>Producto</th><th class="m-der">Cantidad</th><th class="m-der">Costo unit.</th><th class="m-der">Subtotal</th><th></th></tr></thead>
        <tbody>
          <tr *ngFor="let l of lineas; let i = index">
            <td>{{ l.nombre }}</td>
            <td class="m-der"><input type="number" min="1" step="1" [(ngModel)]="l.cantidad" style="width:5rem"></td>
            <td class="m-der"><input type="number" min="0" step="0.01" [(ngModel)]="l.costo_unitario" style="width:6rem"></td>
            <td class="m-der">{{ l.cantidad * l.costo_unitario | number:'1.2-2' }}</td>
            <td><button class="m-btn m-btn-peligro m-btn-sm" (click)="lineas.splice(i, 1)">✕</button></td>
          </tr>
          <tr><td colspan="3" class="m-der"><strong>Total</strong></td>
              <td class="m-der"><strong>S/ {{ total | number:'1.2-2' }}</strong></td><td></td></tr>
        </tbody>
      </table>

      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="guardando || !proveedorId || lineas.length === 0" (click)="guardar()">
          {{ guardando ? 'Guardando…' : (orden ? 'Guardar cambios' : 'Emitir orden') }}</button>
        <button class="m-btn m-btn-secundario" (click)="cancelado.emit()">Cancelar</button>
      </div>
    </div>
  `,
})
export class OrdenFormularioComponent implements OnInit {
  private svc = inject(ComprasService);
  private proveedoresSvc = inject(ProveedoresService);
  private productosSvc = inject(ProductosService);

  @Input() orden: OrdenCompraDetalle | null = null;
  @Output() guardado  = new EventEmitter<{ id: number; mensaje: string }>();
  @Output() cancelado = new EventEmitter<void>();

  proveedores: Proveedor[] = [];
  productos: ProductoInventario[] = [];
  proveedorId = 0;
  condicion: CondicionPago = 'contado';
  fechaEntrega = '';
  notas = '';
  lineas: Linea[] = [];
  actual = { producto_id: 0, cantidad: 1, costo_unitario: 0 };
  guardando = false;
  error = '';

  get diasCredito(): number {
    return this.proveedores.find(p => p.id === this.proveedorId)?.dias_credito ?? 0;
  }

  get total(): number {
    return +this.lineas.reduce((s, l) => s + l.cantidad * l.costo_unitario, 0).toFixed(2);
  }

  async ngOnInit() {
    try {
      [this.proveedores, this.productos] = await Promise.all([
        firstValueFrom(this.proveedoresSvc.listar()), firstValueFrom(this.productosSvc.listar())]);
    } catch (e) {
      this.error = mensajeError(e, 'No se pudieron cargar proveedores y productos.');
    }
    const o = this.orden;
    if (o) {
      this.proveedorId = o.proveedor_id;
      this.condicion = o.condicion_pago;
      this.fechaEntrega = o.fecha_entrega ?? '';
      this.notas = o.notas;
      this.lineas = o.detalle.map(d => ({ producto_id: d.producto_id, nombre: d.producto_nombre,
                                          cantidad: d.cantidad, costo_unitario: d.costo_unitario }));
    }
  }

  agregar() {
    const p = this.productos.find(x => x.id === this.actual.producto_id);
    if (!p) return;
    const existente = this.lineas.find(l => l.producto_id === p.id);
    if (existente) existente.cantidad += Math.floor(this.actual.cantidad);
    else this.lineas.push({ producto_id: p.id, nombre: p.nombre, cantidad: Math.floor(this.actual.cantidad),
                            costo_unitario: this.actual.costo_unitario || 0 });
    this.actual = { producto_id: 0, cantidad: 1, costo_unitario: 0 };
  }

  async guardar() {
    this.guardando = true;
    this.error = '';
    const datos = {
      proveedor_id: this.proveedorId, condicion_pago: this.condicion,
      fecha_entrega: this.fechaEntrega || null, notas: this.notas,
      items: this.lineas.map(l => ({ producto_id: l.producto_id, cantidad: Math.floor(l.cantidad),
                                     costo_unitario: Number(l.costo_unitario) || 0 })),
    };
    try {
      const r = await firstValueFrom(this.orden ? this.svc.actualizarOrden(this.orden.id, datos) : this.svc.crearOrden(datos));
      this.guardado.emit({ id: r.orden.id,
        mensaje: `Orden ${r.orden.numero} ${this.orden ? 'actualizada' : 'emitida'} (S/ ${r.orden.total.toFixed(2)}).` });
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo guardar la orden.');
    } finally {
      this.guardando = false;
    }
  }
}
