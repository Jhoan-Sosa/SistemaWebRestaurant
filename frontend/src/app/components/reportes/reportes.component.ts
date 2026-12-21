import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { ReportesService } from '../../services/reportes.service';
import { FormatoExportacion, FormatoValor, ParametrosReporte, Reporte, ReporteCatalogo } from '../../models/reportes.models';
import { Periodo, periodoMesActual } from '../../models/finanzas.models';
import { mensajeError } from '../../models/metodos-pago';
import { PeriodoFiltroComponent } from '../compartidos/periodo-filtro.component';

const MONEDA = new Intl.NumberFormat('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const ENTERO = new Intl.NumberFormat('es-PE', { maximumFractionDigits: 0 });

/**
 * RF-10: generación de reportes. Selecciona el reporte y el período, lo muestra
 * en pantalla (visor genérico: resumen + tablas) y lo exporta a PDF o Excel.
 */
@Component({
  selector: 'app-reportes',
  standalone: true,
  imports: [CommonModule, FormsModule, PeriodoFiltroComponent],
  template: `
    <div class="m-tabs">
      <button *ngFor="let r of catalogo" class="m-tab" [class.activo]="r.tipo === tipo" (click)="elegir(r)">{{ r.nombre }}</button>
    </div>

    <p class="ayuda" *ngIf="actual">{{ actual.descripcion }}</p>

    <div class="m-barra">
      <app-periodo-filtro *ngIf="actual?.usa_periodo" [periodo]="periodo" textoBoton="Generar" (aplicar)="generar()" />
      <button *ngIf="actual && !actual.usa_periodo" class="m-btn m-btn-primario" (click)="generar()">Actualizar</button>
      <select *ngIf="tipo === 'ventas'" [(ngModel)]="agrupar" (change)="generar()">
        <option value="dia">Por día</option><option value="semana">Por semana</option><option value="mes">Por mes</option>
      </select>
      <label *ngIf="tipo === 'productos-mas-vendidos'" class="m-check">Top
        <select [(ngModel)]="limite" (change)="generar()"><option [ngValue]="10">10</option><option [ngValue]="20">20</option>
          <option [ngValue]="50">50</option><option [ngValue]="100">100</option></select></label>
      <span class="m-espacio"></span>
      <button class="m-btn m-btn-secundario" [disabled]="!reporte || exportando" (click)="exportar('pdf')">⬇ PDF</button>
      <button class="m-btn m-btn-secundario" [disabled]="!reporte || exportando" (click)="exportar('excel')">⬇ Excel</button>
    </div>

    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="cargando" class="m-vacio">Generando reporte…</div>

    <ng-container *ngIf="reporte && !cargando">
      <div class="m-tarjeta">
        <h3 style="margin-bottom:.2rem">{{ reporte.titulo }}</h3>
        <p class="ayuda" style="margin:0 0 1rem">{{ reporte.subtitulo }} · generado {{ reporte.generado_en }}</p>
        <div class="m-resumen">
          <div class="m-dato" *ngFor="let d of reporte.resumen"><span>{{ d.etiqueta }}</span><strong>{{ valor(d.valor, d.formato) }}</strong></div>
        </div>
      </div>

      <div class="m-tarjeta" *ngFor="let t of reporte.tablas">
        <h3>{{ t.titulo }}</h3>
        <div *ngIf="t.filas.length === 0" class="ayuda">Sin datos en el período.</div>
        <div class="m-tabla-envoltura" *ngIf="t.filas.length > 0">
          <table class="m-tabla">
            <thead><tr><th *ngFor="let c of t.columnas" [class.m-der]="numerico(c.formato)">{{ c.titulo }}</th></tr></thead>
            <tbody>
              <tr *ngFor="let f of t.filas">
                <td *ngFor="let c of t.columnas" [class.m-der]="numerico(c.formato)" class="m-nowrap">{{ valor(f[c.clave], c.formato) }}</td>
              </tr>
              <tr *ngIf="t.totales">
                <td *ngFor="let c of t.columnas" [class.m-der]="numerico(c.formato)">
                  <strong>{{ celdaTotal(t.totales[c.clave], c.formato) }}</strong></td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </ng-container>
  `,
})
export class ReportesComponent implements OnInit {
  private svc = inject(ReportesService);

  catalogo: ReporteCatalogo[] = [];
  tipo = '';
  periodo: Periodo = periodoMesActual();
  agrupar: 'dia' | 'semana' | 'mes' = 'dia';
  limite = 20;
  reporte: Reporte | null = null;
  cargando = false;
  exportando = false;
  error = '';

  get actual(): ReporteCatalogo | undefined {
    return this.catalogo.find(r => r.tipo === this.tipo);
  }

  async ngOnInit() {
    try {
      this.catalogo = await firstValueFrom(this.svc.catalogo());
      if (this.catalogo.length) this.elegir(this.catalogo[0]);
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo cargar el catálogo de reportes.');
    }
  }

  elegir(r: ReporteCatalogo) {
    this.tipo = r.tipo;
    this.generar();
  }

  private parametros(): ParametrosReporte {
    const p: ParametrosReporte = this.actual?.usa_periodo ? { ...this.periodo } : {};
    if (this.tipo === 'ventas') p.agrupar = this.agrupar;
    if (this.tipo === 'productos-mas-vendidos') p.limite = this.limite;
    return p;
  }

  async generar() {
    this.cargando = true;
    this.error = '';
    try {
      this.reporte = await firstValueFrom(this.svc.generar(this.tipo, this.parametros()));
    } catch (e) {
      this.reporte = null;
      this.error = mensajeError(e, 'No se pudo generar el reporte.');
    } finally {
      this.cargando = false;
    }
  }

  async exportar(formato: FormatoExportacion) {
    this.exportando = true;
    this.error = '';
    try {
      const resp = await firstValueFrom(this.svc.exportar(this.tipo, this.parametros(), formato));
      this.svc.descargar(resp, `reporte_${this.tipo}.${formato === 'pdf' ? 'pdf' : 'xlsx'}`);
    } catch (e: any) {
      // La respuesta de error llega como Blob: extraer el JSON {error}
      let mensaje = 'No se pudo exportar el reporte.';
      try { mensaje = JSON.parse(await (e?.error as Blob).text()).error ?? mensaje; } catch { /* sin detalle */ }
      this.error = mensaje;
    } finally {
      this.exportando = false;
    }
  }

  numerico(formato: FormatoValor): boolean {
    return formato === 'moneda' || formato === 'entero' || formato === 'porcentaje';
  }

  celdaTotal(v: any, formato: FormatoValor): string {
    return v === undefined || v === null ? '' : typeof v === 'string' ? v : this.valor(v, formato);
  }

  valor(v: any, formato: FormatoValor): string {
    if (v === null || v === undefined || v === '') return '—';
    switch (formato) {
      case 'moneda':     return 'S/ ' + MONEDA.format(Number(v));
      case 'entero':     return ENTERO.format(Number(v));
      case 'porcentaje': return MONEDA.format(Number(v)) + ' %';
      case 'fecha': {
        const [a, m, d] = String(v).slice(0, 10).split('-');
        return d ? `${d}/${m}/${a}` : String(v);
      }
      default: return String(v);
    }
  }
}
