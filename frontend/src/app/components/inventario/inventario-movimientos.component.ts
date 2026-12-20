import { Component, EventEmitter, Input, OnInit, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { InventarioService } from '../../services/inventario.service';
import { ProductosService } from '../../services/productos.service';
import {
  ETIQUETAS_MOTIVO, MOTIVOS_MANUALES, MovimientoInventario, MovimientoManual, ProductoInventario,
} from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';

/** Historial de movimientos (kardex) y registro de entradas/salidas manuales. */
@Component({
  selector: 'app-inventario-movimientos',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-tarjeta">
      <h3>Registrar movimiento manual</h3>
      <div class="m-form">
        <label>Producto *
          <select [(ngModel)]="nuevo.producto_id">
            <option [ngValue]="0">— Selecciona —</option>
            <option *ngFor="let p of productos" [ngValue]="p.id">{{ p.nombre }} (stock {{ p.stock }})</option>
          </select>
        </label>
        <label>Tipo *
          <select [(ngModel)]="nuevo.tipo">
            <option value="entrada">Entrada (+)</option>
            <option value="salida">Salida (−)</option>
          </select>
        </label>
        <label>Cantidad *
          <input type="number" min="1" step="1" [(ngModel)]="nuevo.cantidad">
        </label>
        <label>Motivo
          <select [(ngModel)]="nuevo.motivo">
            <option *ngFor="let m of motivosManuales" [value]="m">{{ etiquetas[m] }}</option>
          </select>
        </label>
        <label class="m-ancho">Notas
          <input [(ngModel)]="nuevo.notas" maxlength="300">
        </label>
      </div>
      <p class="ayuda" style="margin:.8rem 0 0">Las ventas, anulaciones y compras generan sus movimientos automáticamente.</p>
      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="!nuevo.producto_id || nuevo.cantidad < 1 || guardando"
                (click)="registrar()">Registrar movimiento</button>
      </div>
    </div>

    <div class="m-barra">
      <select [(ngModel)]="filtroProducto" (ngModelChange)="cargar()">
        <option [ngValue]="0">Todos los productos</option>
        <option *ngFor="let p of productos" [ngValue]="p.id">{{ p.nombre }}</option>
      </select>
      <select [(ngModel)]="filtroTipo" (ngModelChange)="cargar()">
        <option value="">Entradas y salidas</option>
        <option value="entrada">Sólo entradas</option>
        <option value="salida">Sólo salidas</option>
      </select>
      <select [(ngModel)]="filtroMotivo" (ngModelChange)="cargar()">
        <option value="">Todos los motivos</option>
        <option *ngFor="let m of motivos" [value]="m">{{ etiquetas[m] }}</option>
      </select>
      <button class="m-btn m-btn-secundario" (click)="cargar()">↺ Actualizar</button>
    </div>

    <div *ngIf="movimientos.length === 0" class="m-vacio">No hay movimientos registrados.</div>
    <div class="m-tabla-envoltura" *ngIf="movimientos.length > 0">
      <table class="m-tabla">
        <thead><tr><th>Fecha</th><th>Producto</th><th>Tipo</th><th>Motivo</th><th class="m-der">Cantidad</th>
                   <th class="m-der">Stock</th><th>Referencia</th><th>Usuario</th><th>Notas</th></tr></thead>
        <tbody>
          <tr *ngFor="let m of movimientos">
            <td class="m-nowrap">{{ m.creado_en | date:'dd/MM/yy HH:mm' }}</td>
            <td>{{ m.producto_nombre }}</td>
            <td [class.m-entrada]="m.tipo === 'entrada'" [class.m-salida]="m.tipo === 'salida'">
              {{ m.tipo === 'entrada' ? '▲ Entrada' : '▼ Salida' }}</td>
            <td>{{ etiquetas[m.motivo] || m.motivo }}</td>
            <td class="m-der">{{ m.tipo === 'entrada' ? '+' : '−' }}{{ m.cantidad }}</td>
            <td class="m-der m-nowrap">{{ m.stock_anterior }} → {{ m.stock_nuevo }}</td>
            <td>{{ m.referencia_numero || '—' }}</td>
            <td>{{ m.usuario || '—' }}</td>
            <td>{{ m.notas }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class InventarioMovimientosComponent implements OnInit {
  private svc = inject(InventarioService);
  private productosSvc = inject(ProductosService);

  /** Permite abrir la pestaña ya filtrada por un producto (desde el listado). */
  @Input() productoInicial: number | null = null;
  @Output() cambio = new EventEmitter<void>();

  etiquetas = ETIQUETAS_MOTIVO;
  motivos = Object.keys(ETIQUETAS_MOTIVO);
  motivosManuales = MOTIVOS_MANUALES;

  productos: ProductoInventario[] = [];
  movimientos: MovimientoInventario[] = [];
  filtroProducto = 0;
  filtroTipo = '';
  filtroMotivo = '';
  nuevo: MovimientoManual = this.vacio();
  guardando = false;
  error = '';
  exito = '';

  async ngOnInit() {
    this.filtroProducto = this.productoInicial ?? 0;
    await Promise.all([this.cargarProductos(), this.cargar()]);
  }

  private vacio(): MovimientoManual {
    return { producto_id: 0, tipo: 'entrada', cantidad: 1, motivo: 'ajuste_manual', notas: '' };
  }

  async cargarProductos() {
    try { this.productos = await firstValueFrom(this.productosSvc.listar()); } catch { /* vacío */ }
  }

  async cargar() {
    try {
      this.movimientos = await firstValueFrom(this.svc.movimientos({
        producto_id: this.filtroProducto || undefined,
        tipo: this.filtroTipo || undefined,
        motivo: this.filtroMotivo || undefined,
        limit: 200,
      }));
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar el historial de movimientos.');
    }
  }

  async registrar() {
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      const r = await firstValueFrom(this.svc.registrarMovimiento({
        ...this.nuevo, cantidad: Math.floor(this.nuevo.cantidad),
      }));
      this.exito = `Movimiento registrado. Nuevo stock: ${r.stock}.`;
      this.nuevo = this.vacio();
      await Promise.all([this.cargarProductos(), this.cargar()]);
      this.cambio.emit();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo registrar el movimiento.');
    } finally {
      this.guardando = false;
    }
  }
}
