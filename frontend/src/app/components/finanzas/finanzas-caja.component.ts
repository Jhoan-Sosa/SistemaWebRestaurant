import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { FinanzasService } from '../../services/finanzas.service';
import { Caja, ETIQUETAS_ORIGEN, ResumenCaja, fechaIso } from '../../models/finanzas.models';
import { mensajeError } from '../../models/metodos-pago';

/** RF-09: caja diaria — apertura, efectivo esperado (ingresos − egresos en efectivo), arqueo y cierre. */
@Component({
  selector: 'app-finanzas-caja',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-barra">
      <label class="m-check">Día <input type="date" [(ngModel)]="fecha" [max]="hoy" (change)="cargar()"></label>
      <button class="m-btn m-btn-secundario" (click)="fecha = hoy; cargar()">Hoy</button>
    </div>

    <ng-container *ngIf="caja">
      <div class="m-resumen">
        <div class="m-dato"><span>Estado</span>
          <strong><span class="m-etiqueta" [ngClass]="caja.estado === 'abierta' ? 'm-ok' : caja.estado === 'cerrada' ? 'm-neutro' : 'm-aviso'">
            {{ caja.estado === 'sin_abrir' ? 'Sin abrir' : caja.estado === 'abierta' ? 'Abierta' : 'Cerrada' }}</span></strong></div>
        <div class="m-dato"><span>Apertura</span><strong>S/ {{ caja.monto_apertura | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>+ Ingresos en efectivo</span><strong class="m-entrada">S/ {{ caja.ingresos_efectivo | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>− Egresos en efectivo</span><strong class="m-salida">S/ {{ caja.egresos_efectivo | number:'1.2-2' }}</strong></div>
        <div class="m-dato"><span>= Efectivo esperado</span><strong>S/ {{ caja.efectivo_esperado | number:'1.2-2' }}</strong></div>
      </div>

      <!-- Apertura -->
      <div class="m-tarjeta" *ngIf="caja.estado === 'sin_abrir' && caja.es_hoy">
        <h3>Abrir caja de hoy</h3>
        <div class="m-form">
          <label>Fondo inicial (S/) <input type="number" min="0" step="0.01" [(ngModel)]="montoApertura"></label>
          <label class="m-ancho">Notas <input [(ngModel)]="notas" maxlength="300"></label>
        </div>
        <div class="m-acciones">
          <button class="m-btn m-btn-primario" [disabled]="guardando || montoApertura < 0" (click)="abrir()">Abrir caja</button>
        </div>
      </div>
      <p class="ayuda" *ngIf="caja.estado === 'sin_abrir' && !caja.es_hoy">Ese día no se abrió caja.</p>

      <!-- Cierre / arqueo -->
      <div class="m-tarjeta" *ngIf="caja.estado === 'abierta'">
        <h3>Arqueo y cierre de caja</h3>
        <div class="m-form">
          <label>Efectivo contado (S/) <input type="number" min="0" step="0.01" [(ngModel)]="montoContado"></label>
          <label>Diferencia
            <input [value]="(diferencia >= 0 ? '+' : '') + diferencia.toFixed(2)" disabled
                   [style.color]="diferencia < 0 ? 'var(--error)' : diferencia > 0 ? 'var(--ok)' : ''"></label>
          <label class="m-ancho">Notas de cierre <input [(ngModel)]="notas" maxlength="300"></label>
        </div>
        <p class="ayuda" style="margin:.6rem 0 0">Al cerrar ya no se podrán registrar ni anular ingresos/egresos manuales
          ni pagos a proveedores en efectivo de este día.</p>
        <div class="m-acciones">
          <button class="m-btn m-btn-primario" [disabled]="guardando || montoContado < 0" (click)="cerrar()">Cerrar caja</button>
        </div>
      </div>

      <div class="m-tarjeta" *ngIf="caja.estado === 'cerrada' && caja.caja">
        <h3>Cierre registrado</h3>
        <p style="margin:0">Esperado S/ {{ caja.caja.monto_esperado | number:'1.2-2' }} · Contado S/ {{ caja.caja.monto_contado | number:'1.2-2' }}
          · Diferencia <strong [class.m-salida]="(caja.caja.diferencia ?? 0) < 0">S/ {{ caja.caja.diferencia | number:'1.2-2' }}</strong>
          · por {{ caja.caja.cerrada_por_nombre }} el {{ caja.caja.cerrada_en | date:'dd/MM/yy HH:mm' }}</p>
        <p class="ayuda" *ngIf="caja.efectivo_esperado !== caja.caja.monto_esperado" style="margin:.5rem 0 0">
          Hubo movimientos en efectivo después del cierre (p. ej. ventas): el esperado actual es S/ {{ caja.efectivo_esperado | number:'1.2-2' }}.</p>
      </div>

      <h3 style="font-size:1rem;margin:1rem 0 .6rem">Movimientos en efectivo del día</h3>
      <div *ngIf="caja.movimientos.length === 0" class="ayuda">Sin movimientos en efectivo.</div>
      <table class="m-tabla" *ngIf="caja.movimientos.length > 0">
        <thead><tr><th>Hora</th><th>Origen</th><th>Referencia</th><th>Concepto</th><th class="m-der">Monto</th></tr></thead>
        <tbody>
          <tr *ngFor="let m of caja.movimientos">
            <td>{{ m.momento | date:'HH:mm' }}</td><td>{{ origen(m.origen) }}</td><td>{{ m.referencia }}</td><td>{{ m.concepto }}</td>
            <td class="m-der" [class.m-entrada]="m.tipo === 'ingreso'" [class.m-salida]="m.tipo === 'egreso'">
              {{ m.tipo === 'ingreso' ? '+' : '−' }} {{ m.monto | number:'1.2-2' }}</td>
          </tr>
        </tbody>
      </table>
    </ng-container>

    <h3 style="font-size:1rem;margin:1.2rem 0 .6rem">Historial de cajas</h3>
    <div *ngIf="historial.length === 0" class="ayuda">Aún no se abrió ninguna caja.</div>
    <table class="m-tabla" *ngIf="historial.length > 0">
      <thead><tr><th>Día</th><th>Estado</th><th class="m-der">Apertura</th><th class="m-der">Esperado</th>
                 <th class="m-der">Contado</th><th class="m-der">Diferencia</th><th>Cerrada por</th></tr></thead>
      <tbody>
        <tr *ngFor="let h of historial" class="m-clic" (click)="fecha = h.fecha; cargar()">
          <td>{{ h.fecha | date:'dd/MM/yy' }}</td><td>{{ h.estado === 'abierta' ? 'Abierta' : 'Cerrada' }}</td>
          <td class="m-der">{{ h.monto_apertura | number:'1.2-2' }}</td>
          <td class="m-der">{{ h.monto_esperado === null ? '—' : (h.monto_esperado | number:'1.2-2') }}</td>
          <td class="m-der">{{ h.monto_contado === null ? '—' : (h.monto_contado | number:'1.2-2') }}</td>
          <td class="m-der" [class.m-salida]="(h.diferencia ?? 0) < 0">{{ h.diferencia === null ? '—' : (h.diferencia | number:'1.2-2') }}</td>
          <td>{{ h.cerrada_por || '—' }}</td>
        </tr>
      </tbody>
    </table>
  `,
})
export class FinanzasCajaComponent implements OnInit {
  private svc = inject(FinanzasService);

  hoy = fechaIso();
  fecha = this.hoy;
  caja: ResumenCaja | null = null;
  historial: Caja[] = [];
  montoApertura = 0;
  montoContado = 0;
  notas = '';
  guardando = false;
  error = '';
  exito = '';

  get diferencia(): number {
    return +((Number(this.montoContado) || 0) - (this.caja?.efectivo_esperado ?? 0)).toFixed(2);
  }

  origen(clave: string) { return ETIQUETAS_ORIGEN[clave] ?? clave; }

  ngOnInit() { this.cargar(); }

  async cargar() {
    this.error = '';
    try {
      [this.caja, this.historial] = await Promise.all([
        firstValueFrom(this.svc.caja(this.fecha)), firstValueFrom(this.svc.historialCajas())]);
      this.montoContado = this.caja.efectivo_esperado;
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar la caja.');
    }
  }

  async abrir() {
    await this.accion(() => firstValueFrom(this.svc.abrirCaja(Number(this.montoApertura) || 0, this.notas)), 'Caja abierta.');
  }

  async cerrar() {
    if (!confirm(`¿Cerrar la caja con S/ ${Number(this.montoContado).toFixed(2)} contados (diferencia ${this.diferencia.toFixed(2)})?`)) return;
    await this.accion(() => firstValueFrom(this.svc.cerrarCaja(Number(this.montoContado) || 0, this.notas, this.caja!.fecha)),
                      'Caja cerrada.');
  }

  private async accion(fn: () => Promise<unknown>, mensaje: string) {
    this.guardando = true;
    this.error = ''; this.exito = '';
    try {
      await fn();
      this.exito = mensaje;
      this.notas = '';
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo completar la operación.');
    } finally {
      this.guardando = false;
    }
  }
}
