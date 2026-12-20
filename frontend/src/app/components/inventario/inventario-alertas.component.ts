import { Component, EventEmitter, OnInit, Output, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { InventarioService } from '../../services/inventario.service';
import { AlertasStock } from '../../models/inventario.models';
import { mensajeError } from '../../models/metodos-pago';

/** Alertas de stock bajo y configuración del umbral global. */
@Component({
  selector: 'app-inventario-alertas',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <div *ngIf="exito" class="alerta alerta-ok">{{ exito }}</div>

    <div class="m-tarjeta">
      <h3>Umbral global de stock bajo</h3>
      <div class="m-barra" style="margin:0">
        <input type="number" min="0" step="1" [(ngModel)]="umbral" style="width:110px">
        <button class="m-btn m-btn-primario" [disabled]="umbral === null || umbral < 0" (click)="guardarUmbral()">Guardar umbral</button>
        <span class="ayuda" style="margin:0">Un producto entra en alerta cuando su stock es menor o igual a su mínimo
          propio o, si no tiene, a este umbral.</span>
      </div>
    </div>

    <div *ngIf="datos && datos.total === 0" class="tarjeta vacia">
      <h3>Sin alertas</h3>
      <p>Todos los productos activos están por encima de su umbral de stock.</p>
    </div>

    <div class="m-tabla-envoltura" *ngIf="datos && datos.total > 0">
      <table class="m-tabla">
        <thead><tr><th>Código</th><th>Producto</th><th>Categoría</th><th class="m-der">Stock</th>
                   <th class="m-der">Umbral</th><th>Nivel</th></tr></thead>
        <tbody>
          <tr *ngFor="let p of datos.productos">
            <td>{{ p.codigo }}</td>
            <td>{{ p.nombre }}</td>
            <td>{{ p.categoria }}</td>
            <td class="m-der"><strong>{{ p.stock }}</strong></td>
            <td class="m-der">{{ p.umbral }} <small *ngIf="p.umbral_propio">(propio)</small></td>
            <td>
              <span class="m-etiqueta" [class.m-alerta]="p.stock === 0" [class.m-aviso]="p.stock > 0">
                {{ p.stock === 0 ? 'Agotado' : 'Stock bajo' }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class InventarioAlertasComponent implements OnInit {
  private svc = inject(InventarioService);

  @Output() cambio = new EventEmitter<number>();

  datos: AlertasStock | null = null;
  umbral: number | null = null;
  error = '';
  exito = '';

  async ngOnInit() { await this.cargar(); }

  async cargar() {
    try {
      this.datos  = await firstValueFrom(this.svc.alertas());
      this.umbral = this.datos.umbral_global;
      this.cambio.emit(this.datos.total);
    } catch (e) {
      this.error = mensajeError(e, 'No se pudieron cargar las alertas.');
    }
  }

  async guardarUmbral() {
    if (this.umbral === null) return;
    this.error = ''; this.exito = '';
    try {
      await firstValueFrom(this.svc.actualizarUmbral(Math.floor(this.umbral)));
      this.exito = `Umbral global actualizado a ${Math.floor(this.umbral)} unidades.`;
      await this.cargar();
    } catch (e) {
      this.error = mensajeError(e, 'No se pudo actualizar el umbral.');
    }
  }
}
