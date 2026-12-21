import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ComprasService } from '../../services/compras.service';
import { Compra } from '../../models/inventario.models';
import { etiquetaMetodoPago, mensajeError } from '../../models/metodos-pago';

/** Historial de compras: recepciones de órdenes y compras directas, con condición de pago y saldo por pagar. */
@Component({
  selector: 'app-compras-historial',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div *ngIf="error" class="alerta alerta-error">{{ error }}</div>
    <p class="ayuda">Cada compra ingresó su mercadería al inventario. Las compras directas (sin orden) se registran en
      <a routerLink="/inventario">Inventario → Compras</a>; los pagos de compras a crédito, en
      <a routerLink="/finanzas">Finanzas → Cuentas por pagar</a>.</p>
    <div *ngIf="compras.length === 0" class="m-vacio">Aún no hay compras registradas.</div>
    <div class="m-tabla-envoltura" *ngIf="compras.length > 0">
      <table class="m-tabla">
        <thead><tr><th>Número</th><th>Fecha</th><th>Proveedor</th><th>Orden</th><th>Condición</th>
                   <th class="m-der">Ítems</th><th class="m-der">Total</th><th class="m-der">Saldo</th></tr></thead>
        <tbody>
          <tr *ngFor="let c of compras">
            <td>{{ c.numero }}</td>
            <td>{{ c.fecha | date:'dd/MM/yy HH:mm' }}</td>
            <td>{{ c.proveedor_nombre || c.proveedor || '—' }}</td>
            <td>{{ c.orden_numero || 'Directa' }}</td>
            <td>{{ c.condicion_pago === 'credito'
                    ? 'Crédito' + (c.fecha_vencimiento ? ' (vence ' + (c.fecha_vencimiento | date:'dd/MM/yy') + ')' : '')
                    : 'Contado' + (c.metodo_pago ? ' · ' + metodo(c.metodo_pago) : '') }}</td>
            <td class="m-der">{{ c.items }}</td>
            <td class="m-der">S/ {{ c.total | number:'1.2-2' }}</td>
            <td class="m-der"><span [class.m-salida]="(c.saldo ?? 0) > 0">S/ {{ (c.saldo ?? 0) | number:'1.2-2' }}</span></td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
})
export class ComprasHistorialComponent implements OnInit {
  private svc = inject(ComprasService);
  compras: Compra[] = [];
  error = '';
  metodo = etiquetaMetodoPago;

  async ngOnInit() {
    try { this.compras = await firstValueFrom(this.svc.listar({ limit: 200 })); }
    catch (e) { this.error = mensajeError(e, 'No se pudieron cargar las compras.'); }
  }
}
