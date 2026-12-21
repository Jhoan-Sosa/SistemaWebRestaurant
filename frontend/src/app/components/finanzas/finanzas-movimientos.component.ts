import { Component, Input, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { FinanzasService } from '../../services/finanzas.service';
import {
  ETIQUETAS_CATEGORIA, ETIQUETAS_ORIGEN, MovimientoFlujo, NuevoMovimiento, Periodo, ResumenFlujo,
  TipoMovimientoFinanciero, fechaIso, periodoMesActual,
} from '../../models/finanzas.models';
import { METODOS_PAGO, etiquetaMetodoPago, mensajeError } from '../../models/metodos-pago';
import { PeriodoFiltroComponent } from '../compartidos/periodo-filtro.component';

/**
 * RF-09: ingresos o egresos (según [tipo]). Lista los movimientos reales del
 * período (ventas, cobros, compras, pagos a proveedores y manuales) y permite
 * registrar/anular movimientos manuales.
 */
@Component({
  selector: 'app-finanzas-movimientos',
  standalone: true,
  imports: [CommonModule, FormsModule, PeriodoFiltroComponent],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-tarjeta">
      <h3>Registrar {{ tipo }} manual</h3>
      <div class="m-form">
        <label>Categoría
          <select [(ngModel)]="form.categoria">
            <option *ngFor="let c of categorias" [value]="c">{{ etiquetaCategoria(c) }}</option>
          </select>
        </label>
        <label class="m-ancho">Concepto *
          <input [(ngModel)]="form.concepto" maxlength="150" [placeholder]="tipo === 'egreso' ? 'Ej. Recibo de luz de diciembre' : 'Ej. Aporte del socio'">
        </label>
        <label>Monto (S/) * <input type="number" min="0.01" step="0.01" [(ngModel)]="form.monto"></label>
        <label>Método de pago
          <select [(ngModel)]="form.metodo_pago">
            <option *ngFor="let m of metodos" [value]="m.valor">{{ m.etiqueta }}</option>
          </select>
        </label>
        <label>Fecha <input type="date" [(ngModel)]="form.fecha" [max]="hoy"></label>
        <label>Notas <input [(ngModel)]="form.notas" maxlength="300"></label>
      </div>
      <div class="m-acciones">
        <button class="m-btn m-btn-primario" [disabled]="guardando || !form.concepto.trim() || !(form.monto > 0)" (click)="registrar()">
          {{ guardando ? 'Registrando…' : 'Registrar ' + tipo }}</button>
      </div>
    </div>

    <div class="m-barra">
      <app-periodo-filtro [periodo]="periodo" (aplicar)="cargar()" />
      <select [(ngModel)]="metodoFiltro" (change)="cargar()">
        <option value="">Todos los métodos</option>
        <option *ngFor="let m of metodos" [value]="m.valor">{{ m.etiqueta }}</option>
      </select>
    </div>

    <div class="m-resumen" *ngIf="datos">
      <div class="m-dato"><span>Total {{ tipo }}s</span>
        <strong [class.m-entrada]="tipo === 'ingreso'" [class.m-salida]="tipo === 'egreso'">S/ {{ datos.total | number:'1.2-2' }}</strong></div>
      <div class="m-dato" *ngFor="let g of datos.por_origen"><span>{{ origen(g.clave) }} ({{ g.cantidad }})</span>
        <strong>S/ {{ g.total | number:'1.2-2' }}</strong></div>
    </div>

    <div *ngIf="datos && datos.movimientos.length === 0" class="m-vacio">Sin {{ tipo }}s en el período.</div>
    <div class="m-tabla-envoltura" *ngIf="datos && datos.movimientos.length > 0">
      <table class="m-tabla">
        <thead><tr><th>Fecha</th><th>Origen</th><th>Referencia</th><th>Concepto</th><th>Método</th>
                   <th class="m-der">Monto</th><th></th></tr></thead>
        <tbody>
          <tr *ngFor="let m of datos.movimientos">
            <td class="m-nowrap">{{ m.fecha | date:'dd/MM/yy' }}</td>
            <td>{{ origen(m.origen) }}</td>
            <td>{{ m.origen === 'manual' ? etiquetaCategoria(m.referencia) : m.referencia }}</td>
            <td>{{ m.concepto }}</td>
            <td>{{ metodo(m.metodo_pago) }}</td>
            <td class="m-der">S/ {{ m.monto | number:'1.2-2' }}</td>
            <td><button *ngIf="m.origen === 'manual'" class="m-btn m-btn-peligro m-btn-sm" (click)="anular(m)">Anular</button></td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class FinanzasMovimientosComponent implements OnInit {
  private svc = inject(FinanzasService);

  @Input() tipo: TipoMovimientoFinanciero = 'ingreso';

  periodo: Periodo = periodoMesActual();
  metodoFiltro = '';
  datos: ResumenFlujo | null = null;
  categorias: string[] = [];
  metodos = METODOS_PAGO;
  hoy = fechaIso();
  form: NuevoMovimiento & { fecha: string } = this.vacio();
  guardando = false;
  error = '';
  exito = '';
  metodo = etiquetaMetodoPago;

  origen(clave: string) { return ETIQUETAS_ORIGEN[clave] ?? clave; }
  etiquetaCategoria(clave: string) { return ETIQUETAS_CATEGORIA[clave] ?? clave; }

  private vacio(): NuevoMovimiento & { fecha: string } {
    return { categoria: this.categorias?.[0] ?? '', concepto: '', monto: 0, metodo_pago: 'efectivo', fecha: fechaIso(), notas: '' };
  }

  async ngOnInit() {
    try {
      const op = await firstValueFrom(this.svc.opciones());
      this.categorias = op.categorias[this.tipo];
      this.form = this.vacio();
    } catch { /* sin opciones */ }
    await this.cargar();
  }

  async cargar() {
    this.error = '';
    try { this.datos = await firstValueFrom(this.svc.flujo(this.tipo, this.periodo, this.metodoFiltro || undefined)); }
    catch (e) { this.error = mensajeError(e, `No se pudieron cargar los ${this.tipo}s.`); }
  }

  async registrar() {
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.registrar(this.tipo, { ...this.form, monto: Number(this.form.monto) }));
      this.exito = `${this.tipo === 'ingreso' ? 'Ingreso' : 'Egreso'} registrado.`;
      this.form = this.vacio();
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, `No se pudo registrar el ${this.tipo}.`);
    } finally {
      this.guardando = false;
    }
  }

  async anular(m: MovimientoFlujo) {
    const motivo = prompt(`Motivo para anular "${m.concepto}" (S/ ${m.monto.toFixed(2)}):`);
    if (!motivo?.trim()) return;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.anular(m.referencia_id, motivo.trim()));
      this.exito = 'Movimiento anulado.';
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo anular el movimiento.');
    }
  }
}
