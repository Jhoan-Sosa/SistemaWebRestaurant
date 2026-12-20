import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import {
  VentasService, Venta, Producto,
} from '../../services/ventas.service';
import { ClientesService } from '../../services/clientes.service';
import { Cliente } from '../../models/clientes.models';

interface ItemForm {
  producto_id: number;
  producto_nombre: string;
  cantidad: number;
  precio_unitario: number;
  descuento_item: number;
  subtotal_item: number;
}

@Component({
  selector: 'app-ventas',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  styles: [`
    .v-tabs { display: flex; gap: .5rem; margin-bottom: 1.25rem; border-bottom: 2px solid var(--color-borde, #e5e7eb); padding-bottom: .5rem; flex-wrap: wrap; }
    .v-tab { background: none; border: none; cursor: pointer; padding: .45rem .9rem; border-radius: 6px 6px 0 0; font-size: .9rem; color: inherit; opacity: .65; }
    .v-tab:hover { opacity: 1; }
    .v-tab.activo { background: var(--color-acento, #2563eb); color: #fff; opacity: 1; }

    .v-alerta { padding: .7rem 1rem; border-radius: 6px; margin-bottom: 1rem; font-size: .88rem; }
    .v-alerta-error { background: #fef2f2; color: #b91c1c; border: 1px solid #fecaca; }
    .v-alerta-exito { background: #f0fdf4; color: #15803d; border: 1px solid #bbf7d0; }

    .v-filtros { display: flex; gap: .6rem; align-items: center; margin-bottom: 1rem; flex-wrap: wrap; }
    .v-filtros select { padding: .4rem .6rem; border-radius: 6px; border: 1px solid var(--color-borde, #d1d5db); background: var(--color-fondo-entrada, #fff); color: inherit; }

    .v-tabla { width: 100%; border-collapse: collapse; font-size: .88rem; }
    .v-tabla th { text-align: left; padding: .6rem .75rem; border-bottom: 2px solid var(--color-borde, #e5e7eb); font-weight: 600; white-space: nowrap; }
    .v-tabla td { padding: .55rem .75rem; border-bottom: 1px solid var(--color-borde, #f3f4f6); vertical-align: middle; }
    .v-tabla tr.v-anulada td { opacity: .5; text-decoration: line-through; }
    .v-tabla tfoot td { padding: .55rem .75rem; border-top: 2px solid var(--color-borde, #e5e7eb); }

    .v-estado { display: inline-block; padding: .15rem .55rem; border-radius: 999px; font-size: .8rem; font-weight: 600; }
    .v-estado-activa  { background: #dcfce7; color: #15803d; }
    .v-estado-anulada { background: #fee2e2; color: #b91c1c; }
    .v-estado-credito { background: #fef3c7; color: #92400e; }

    .v-acciones { white-space: nowrap; }
    .v-text-right { text-align: right; }
    .v-vacio { text-align: center; padding: 2rem; opacity: .6; }
    .v-cargando { text-align: center; padding: 1.5rem; opacity: .6; }

    .v-detalle { margin-top: 1.25rem; border: 1px solid var(--color-borde, #e5e7eb); border-radius: 8px; padding: 1rem; }
    .v-detalle-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: .75rem; }
    .v-detalle-header h3 { margin: 0; }
    .v-detalle-info { display: flex; gap: 1.5rem; flex-wrap: wrap; font-size: .86rem; opacity: .75; margin-bottom: .75rem; }

    .v-dos-col { display: flex; gap: 1.5rem; flex-wrap: wrap; }
    .v-izq { flex: 2; min-width: 280px; }
    .v-der { flex: 1; min-width: 240px; }

    .v-seccion-titulo { font-weight: 600; margin: 1rem 0 .6rem; font-size: .95rem; }

    .v-form-fila { display: flex; flex-direction: column; gap: .25rem; margin-bottom: .75rem; }
    .v-form-fila label { font-size: .85rem; font-weight: 500; display: flex; flex-direction: column; gap: .3rem; }
    .v-form-inline { flex-direction: row; flex-wrap: wrap; gap: .75rem; }
    .v-form-inline label { flex: 1; min-width: 110px; }

    .v-form-fila input,
    .v-form-fila select,
    .v-form-fila textarea {
      padding: .4rem .6rem; border-radius: 6px;
      border: 1px solid var(--color-borde, #d1d5db);
      background: var(--color-fondo-entrada, #fff);
      color: inherit; font-size: .9rem; width: 100%; box-sizing: border-box;
    }
    .v-form-fila select { min-width: 0; }
    .v-form-fila textarea { resize: vertical; }

    .v-items-pedido { margin-top: 1rem; }
    .v-resumen { background: var(--color-fondo-alt, #f9fafb); border-radius: 8px; padding: .9rem 1rem; margin-bottom: .9rem; }
    .v-resumen-fila { display: flex; justify-content: space-between; padding: .3rem 0; font-size: .9rem; }
    .v-resumen-total { font-size: 1.1rem; font-weight: 700; border-top: 2px solid var(--color-borde, #e5e7eb); margin-top: .4rem; padding-top: .5rem; }

    .v-btn { padding: .45rem .9rem; border-radius: 6px; border: none; cursor: pointer; font-size: .88rem; font-weight: 500; }
    .v-btn-primario { background: var(--color-acento, #2563eb); color: #fff; }
    .v-btn-primario:hover:not(:disabled) { background: var(--color-acento-hover, #1d4ed8); }
    .v-btn-primario:disabled { opacity: .5; cursor: default; }
    .v-btn-secundario { background: transparent; border: 1px solid var(--color-borde, #d1d5db); color: inherit; }
    .v-btn-peligro { background: #fee2e2; color: #b91c1c; }
    .v-btn-peligro:hover { background: #fecaca; }
    .v-btn-grande { width: 100%; padding: .65rem; font-size: .95rem; margin-bottom: .5rem; }
    .v-btn-sm { padding: .25rem .6rem; font-size: .8rem; border-radius: 4px; border: none; cursor: pointer; font-weight: 500; background: var(--color-fondo-alt, #f3f4f6); }
    .v-stock-bajo { color: #b91c1c; font-weight: 600; }
  `],
  template: `
    <!-- TABS -->
    <div class="v-tabs">
      <button class="v-tab" [class.activo]="vista==='lista'"     (click)="ir('lista')">Ventas</button>
      <button class="v-tab" [class.activo]="vista==='crear'"     (click)="ir('crear')">+ Nueva venta</button>
      <a class="v-tab" routerLink="/inventario" title="La gestión de productos está en Inventario">Productos →</a>
    </div>

    <!-- MENSAJES -->
    <div *ngIf="error" class="v-alerta v-alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="v-alerta v-alerta-exito">{{ exito }}</div>

    <!-- ===================== LISTA ===================== -->
    <ng-container *ngIf="vista==='lista'">
      <div class="v-filtros">
        <select (change)="filtrarEstado($event)">
          <option value="">Todas las ventas</option>
          <option value="activa">Activas</option>
          <option value="anulada">Anuladas</option>
        </select>
        <button class="v-btn v-btn-secundario" (click)="cargarVentas()">↺ Actualizar</button>
      </div>

      <div *ngIf="cargando" class="v-cargando">Cargando ventas…</div>

      <div *ngIf="!cargando && ventas.length === 0" class="v-vacio">
        No hay ventas registradas aún.
      </div>

      <table *ngIf="!cargando && ventas.length > 0" class="v-tabla">
        <thead>
          <tr>
            <th>Número</th><th>Fecha</th><th>Total (S/)</th>
            <th>Pago</th><th>Cliente</th><th>Estado</th><th>Cajero</th><th>Acciones</th>
          </tr>
        </thead>
        <tbody>
          <tr *ngFor="let v of ventas" [class.v-anulada]="v.estado==='anulada'">
            <td>{{ v.numero }}</td>
            <td>{{ v.fecha | date:'dd/MM/yy HH:mm' }}</td>
            <td>{{ v.total | number:'1.2-2' }}</td>
            <td>{{ etiqueta(v.metodo_pago) }}</td>
            <td>{{ v.cliente_nombre || '—' }}<span *ngIf="v.condicion_pago==='credito'" class="v-estado v-estado-credito" style="margin-left:.3rem">crédito</span></td>
            <td><span [class]="'v-estado v-estado-' + v.estado">{{ v.estado }}</span></td>
            <td>{{ v.cajero }}</td>
            <td class="v-acciones">
              <button class="v-btn-sm" (click)="verDetalle(v)">
                {{ ventaDetalle?.id === v.id ? '▲ Cerrar' : '▼ Ver' }}
              </button>
              <button *ngIf="v.estado==='activa'" class="v-btn-sm v-btn-peligro"
                      style="margin-left:.4rem" (click)="confirmarAnular(v)">Anular</button>
            </td>
          </tr>
        </tbody>
      </table>

      <!-- DETALLE EXPANDIDO -->
      <div *ngIf="ventaDetalle" class="v-detalle">
        <div class="v-detalle-header">
          <h3>Detalle — {{ ventaDetalle.numero }}</h3>
          <button class="v-btn-sm" (click)="ventaDetalle=null">✕</button>
        </div>
        <div class="v-detalle-info">
          <span>{{ ventaDetalle.fecha | date:'dd/MM/yyyy HH:mm' }}</span>
          <span>Cajero: {{ ventaDetalle.cajero }}</span>
          <span>Pago: {{ etiqueta(ventaDetalle.metodo_pago) }}</span>
          <span *ngIf="ventaDetalle.cliente_nombre">Cliente: {{ ventaDetalle.cliente_nombre }} ({{ ventaDetalle.condicion_pago }})</span>
          <span *ngIf="ventaDetalle.notas">Notas: {{ ventaDetalle.notas }}</span>
        </div>
        <table class="v-tabla">
          <thead>
            <tr><th>Producto</th><th>Cant.</th><th>Precio unit.</th><th>Desc. ítem</th><th>Subtotal</th></tr>
          </thead>
          <tbody>
            <tr *ngFor="let d of ventaDetalle.detalle">
              <td>{{ d.producto_nombre }}</td>
              <td>{{ d.cantidad }}</td>
              <td>{{ d.precio_unitario | number:'1.2-2' }}</td>
              <td>{{ d.descuento_item | number:'1.2-2' }}</td>
              <td>{{ d.subtotal_item | number:'1.2-2' }}</td>
            </tr>
          </tbody>
          <tfoot>
            <tr><td colspan="4" class="v-text-right">Subtotal</td><td>{{ ventaDetalle.subtotal | number:'1.2-2' }}</td></tr>
            <tr *ngIf="ventaDetalle.descuento > 0">
              <td colspan="4" class="v-text-right">− Descuento global</td>
              <td>{{ ventaDetalle.descuento | number:'1.2-2' }}</td>
            </tr>
            <tr><td colspan="4" class="v-text-right"><strong>Total</strong></td><td><strong>S/ {{ ventaDetalle.total | number:'1.2-2' }}</strong></td></tr>
          </tfoot>
        </table>
      </div>
    </ng-container>

    <!-- ===================== CREAR ===================== -->
    <ng-container *ngIf="vista==='crear'">
      <div class="v-dos-col">
        <!-- izquierda: selección de productos -->
        <div class="v-izq">
          <p class="v-seccion-titulo">Agregar producto al pedido</p>

          <div class="v-form-fila">
            <label>Producto
              <select [(ngModel)]="itemActual.producto_id" (ngModelChange)="onSelectProducto()">
                <option [ngValue]="0">— Selecciona —</option>
                <option *ngFor="let p of productos" [ngValue]="p.id">
                  {{ p.nombre }} · S/ {{ p.precio_unitario | number:'1.2-2' }} · Stock: {{ p.stock }}
                </option>
              </select>
            </label>
          </div>

          <div class="v-form-fila v-form-inline">
            <label>Cantidad
              <input type="number" [(ngModel)]="itemActual.cantidad" min="1" [max]="stockMax()">
            </label>
            <label>Precio unit. (S/)
              <input type="number" [(ngModel)]="itemActual.precio_unitario" min="0" step="0.01">
            </label>
            <label>Desc. ítem (S/)
              <input type="number" [(ngModel)]="itemActual.descuento_item" min="0" step="0.01">
            </label>
          </div>

          <button class="v-btn v-btn-primario"
                  [disabled]="!itemActual.producto_id"
                  (click)="agregarItem()">
            + Agregar al pedido
          </button>

          <!-- tabla de ítems -->
          <div *ngIf="items.length > 0" class="v-items-pedido">
            <p class="v-seccion-titulo">Pedido actual ({{ items.length }} ítem{{ items.length !== 1 ? 's' : '' }})</p>
            <table class="v-tabla">
              <thead>
                <tr><th>Producto</th><th>Cant.</th><th>Precio</th><th>Desc.</th><th>Subtotal</th><th></th></tr>
              </thead>
              <tbody>
                <tr *ngFor="let it of items; let i = index">
                  <td>{{ it.producto_nombre }}</td>
                  <td>{{ it.cantidad }}</td>
                  <td>{{ it.precio_unitario | number:'1.2-2' }}</td>
                  <td>{{ it.descuento_item | number:'1.2-2' }}</td>
                  <td>{{ it.subtotal_item | number:'1.2-2' }}</td>
                  <td><button class="v-btn-sm v-btn-peligro" (click)="quitarItem(i)">✕</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>

        <!-- derecha: resumen + pago -->
        <div class="v-der">
          <p class="v-seccion-titulo">Resumen y pago</p>

          <div class="v-resumen">
            <div class="v-resumen-fila">
              <span>Subtotal</span><span>S/ {{ subtotal | number:'1.2-2' }}</span>
            </div>
            <div class="v-form-fila" style="margin:.4rem 0 0">
              <label style="font-size:.82rem;font-weight:500">Descuento global (S/)
                <input type="number" [(ngModel)]="descuentoGlobal" min="0" step="0.01" [max]="subtotal">
              </label>
            </div>
            <div class="v-resumen-fila v-resumen-total">
              <span>Total</span><span>S/ {{ total | number:'1.2-2' }}</span>
            </div>
          </div>

          <div class="v-form-fila">
            <label>Cliente (opcional)
              <select [(ngModel)]="clienteId" (ngModelChange)="onCliente()">
                <option [ngValue]="null">— Venta sin cliente —</option>
                <option *ngFor="let c of clientes" [ngValue]="c.id">
                  {{ c.nombre }}{{ c.saldo_pendiente > 0 ? ' · debe S/ ' + (c.saldo_pendiente | number:'1.2-2') : '' }}
                </option>
              </select>
            </label>
          </div>

          <div class="v-form-fila v-form-inline" *ngIf="clienteId">
            <label>Condición
              <select [(ngModel)]="condicionPago">
                <option value="contado">Contado</option>
                <option value="credito">Crédito (queda saldo)</option>
              </select>
            </label>
            <label *ngIf="condicionPago==='credito'">Pago inicial (S/)
              <input type="number" [(ngModel)]="montoInicial" min="0" step="0.01" [max]="total">
            </label>
          </div>
          <p *ngIf="clienteId && condicionPago==='credito'" style="font-size:.82rem;opacity:.75;margin:-.3rem 0 .75rem">
            Saldo que quedará pendiente: S/ {{ saldoCredito | number:'1.2-2' }}
          </p>

          <div class="v-form-fila">
            <label>Método de pago *
              <select [(ngModel)]="metodoPago">
                <option value="">— Seleccionar —</option>
                <option value="efectivo">Efectivo</option>
                <option value="tarjeta">Tarjeta</option>
                <option value="transferencia">Transferencia bancaria</option>
                <option value="yape">Yape</option>
                <option value="plin">Plin</option>
              </select>
            </label>
          </div>

          <div class="v-form-fila">
            <label>Notas (opcional)
              <textarea [(ngModel)]="notas" rows="2"></textarea>
            </label>
          </div>

          <button class="v-btn v-btn-primario v-btn-grande"
                  [disabled]="!puedoRegistrar || cargando"
                  (click)="registrarVenta()">
            {{ cargando ? 'Registrando…' : 'Registrar venta' }}
          </button>
          <button class="v-btn v-btn-secundario" style="width:100%" (click)="limpiar()">
            Limpiar pedido
          </button>
        </div>
      </div>
    </ng-container>

  `,
})
export class VentasComponent implements OnInit {
  private svc = inject(VentasService);

  vista: 'lista' | 'crear' = 'lista';
  cargando = false;
  error    = '';
  exito    = '';

  // lista
  ventas:        Venta[]      = [];
  ventaDetalle:  Venta | null = null;
  filtroEstado   = '';

  // crear
  productos:         Producto[] = [];
  productoActual:    Producto | null = null;
  itemActual = { producto_id: 0, cantidad: 1, precio_unitario: 0, descuento_item: 0 };
  items:             ItemForm[] = [];
  descuentoGlobal  = 0;
  metodoPago       = '';
  notas            = '';

  // cliente (RF-07)
  private clientesSvc = inject(ClientesService);
  clientes: Cliente[] = [];
  clienteId: number | null = null;
  condicionPago: 'contado' | 'credito' = 'contado';
  montoInicial = 0;

  // ---- computed ----

  get subtotal(): number {
    return +this.items.reduce((s, it) => s + it.subtotal_item, 0).toFixed(2);
  }

  get total(): number {
    return Math.max(0, +(this.subtotal - this.descuentoGlobal).toFixed(2));
  }

  get saldoCredito(): number {
    return Math.max(0, +(this.total - (this.montoInicial || 0)).toFixed(2));
  }

  get puedoRegistrar(): boolean {
    const creditoValido = !(this.clienteId && this.condicionPago === 'credito')
      || ((this.montoInicial || 0) >= 0 && (this.montoInicial || 0) < this.total);
    return this.items.length > 0 && !!this.metodoPago && this.total >= 0 && creditoValido;
  }

  // ---- ciclo de vida ----

  async ngOnInit() {
    await Promise.all([this.cargarVentas(), this.cargarProductos()]);
  }

  // ---- navegación ----

  ir(vista: 'lista' | 'crear') {
    this.vista = vista;
    this.error = '';
    this.exito = '';
    this.ventaDetalle = null;
    if (vista === 'lista')    this.cargarVentas();
    if (vista === 'crear') { this.cargarProductos(); this.cargarClientes(); }
  }

  // ---- lista ----

  async cargarVentas() {
    this.cargando = true;
    this.error = '';
    try {
      this.ventas = await firstValueFrom(this.svc.getVentas(this.filtroEstado || undefined));
    } catch {
      this.error = 'No se pudo cargar el listado de ventas.';
    } finally {
      this.cargando = false;
    }
  }

  async filtrarEstado(e: Event) {
    this.filtroEstado = (e.target as HTMLSelectElement).value;
    await this.cargarVentas();
  }

  async verDetalle(v: Venta) {
    if (this.ventaDetalle?.id === v.id) { this.ventaDetalle = null; return; }
    try {
      this.ventaDetalle = await firstValueFrom(this.svc.getVenta(v.id));
    } catch {
      this.error = 'No se pudo cargar el detalle de la venta.';
    }
  }

  confirmarAnular(v: Venta) {
    const extra = v.condicion_pago === 'credito' ? '\nEl saldo pendiente del cliente se recalculará.' : '';
    if (!confirm(`¿Anular la venta ${v.numero}?\nSe restaurará el stock de los productos.${extra}`)) return;
    this.anular(v);
  }

  async anular(v: Venta) {
    this.cargando = true;
    try {
      const r = await firstValueFrom(this.svc.anularVenta(v.id));
      const devolver = r.cliente?.pagos_a_devolver;
      this.exito = `Venta ${v.numero} anulada. Stock restaurado.`
        + (devolver ? ` El cliente ${r.cliente!.cliente_nombre} había pagado S/ ${devolver.toFixed(2)}: devuélvelo.` : '');
      this.ventaDetalle = null;
      await this.cargarVentas();
    } catch (e: any) {
      this.error = e?.error?.error ?? 'Error al anular la venta.';
    } finally {
      this.cargando = false;
    }
  }

  // ---- crear ----

  async cargarProductos() {
    try {
      this.productos = await firstValueFrom(this.svc.getProductos());
    } catch { /* silent: puede fallar si aún no hay productos */ }
  }

  async cargarClientes() {
    try {
      this.clientes = await firstValueFrom(this.clientesSvc.listar());
    } catch { /* la venta puede registrarse sin cliente */ }
  }

  onCliente() {
    if (!this.clienteId) { this.condicionPago = 'contado'; this.montoInicial = 0; }
  }

  onSelectProducto() {
    const p = this.productos.find(x => x.id === this.itemActual.producto_id) ?? null;
    this.productoActual = p;
    if (p) {
      this.itemActual.precio_unitario = p.precio_unitario;
      this.itemActual.cantidad        = 1;
      this.itemActual.descuento_item  = 0;
    }
  }

  stockMax(): number {
    return this.productoActual?.stock ?? 9999;
  }

  agregarItem() {
    const p = this.productos.find(x => x.id === this.itemActual.producto_id);
    if (!p) return;
    const sub = Math.max(
      0,
      +(this.itemActual.precio_unitario * this.itemActual.cantidad
        - this.itemActual.descuento_item).toFixed(2),
    );
    this.items.push({
      producto_id:     p.id,
      producto_nombre: p.nombre,
      cantidad:        this.itemActual.cantidad,
      precio_unitario: this.itemActual.precio_unitario,
      descuento_item:  this.itemActual.descuento_item,
      subtotal_item:   sub,
    });
    this.itemActual = { producto_id: 0, cantidad: 1, precio_unitario: 0, descuento_item: 0 };
    this.productoActual = null;
  }

  quitarItem(i: number) {
    this.items.splice(i, 1);
  }

  async registrarVenta() {
    if (!this.puedoRegistrar) return;
    this.cargando = true;
    this.error = '';
    try {
      const res = await firstValueFrom(this.svc.crearVenta({
        metodo_pago: this.metodoPago,
        descuento:   this.descuentoGlobal,
        notas:       this.notas,
        ...(this.clienteId ? {
          cliente_id:     this.clienteId,
          condicion_pago: this.condicionPago,
          ...(this.condicionPago === 'credito' ? { monto_inicial: +(this.montoInicial || 0).toFixed(2) } : {}),
        } : {}),
        items:       this.items.map(it => ({
          producto_id:     it.producto_id,
          cantidad:        it.cantidad,
          precio_unitario: it.precio_unitario,
          descuento_item:  it.descuento_item,
        })),
      }));
      const cli = res.venta.cliente;
      this.exito = `Venta ${res.venta.numero} registrada. Total: S/ ${(+res.venta.total).toFixed(2)}`
        + (cli && cli.saldo > 0 ? ` · Saldo pendiente de ${cli.cliente_nombre}: S/ ${cli.saldo.toFixed(2)}` : '');
      this.limpiar();
      await Promise.all([this.cargarProductos(), this.cargarClientes()]);
    } catch (e: any) {
      this.error = e?.error?.error ?? 'Error al registrar la venta.';
    } finally {
      this.cargando = false;
    }
  }

  limpiar() {
    this.items           = [];
    this.itemActual      = { producto_id: 0, cantidad: 1, precio_unitario: 0, descuento_item: 0 };
    this.productoActual  = null;
    this.descuentoGlobal = 0;
    this.metodoPago      = '';
    this.notas           = '';
    this.clienteId       = null;
    this.condicionPago   = 'contado';
    this.montoInicial    = 0;
  }

  // ---- helpers ----

  etiqueta(metodo: string): string {
    const map: Record<string, string> = {
      efectivo: 'Efectivo', tarjeta: 'Tarjeta',
      transferencia: 'Transferencia', yape: 'Yape', plin: 'Plin',
    };
    return map[metodo] ?? metodo;
  }
}
