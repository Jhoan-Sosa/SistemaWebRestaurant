import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';

interface Kpis {
  ventas_hoy: number;
  productos:  number;
  clientes:   number;
  por_cobrar: number;
  por_pagar?: number;
  stock_bajo?: number;
}

@Component({
  selector: 'app-panel',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <p class="saludo">Hola, {{ nombre }}. Este es el resumen de tu negocio.</p>

    <div class="kpis">
      <div class="kpi">
        <span>Ventas de hoy</span>
        <strong>S/ {{ kpis.ventas_hoy | number:'1.2-2' }}</strong>
      </div>
      <div class="kpi">
        <span>Productos</span>
        <strong>{{ kpis.productos }}</strong>
      </div>
      <div class="kpi">
        <span>Clientes</span>
        <strong>{{ kpis.clientes }}</strong>
      </div>
      <div class="kpi">
        <span>Por cobrar</span>
        <strong>S/ {{ kpis.por_cobrar | number:'1.2-2' }}</strong>
      </div>
      <div class="kpi">
        <span>Por pagar</span>
        <strong>S/ {{ (kpis.por_pagar ?? 0) | number:'1.2-2' }}</strong>
      </div>
    </div>

    <div class="alerta alerta-error" *ngIf="(kpis.stock_bajo ?? 0) > 0">
      Hay {{ kpis.stock_bajo }} producto(s) con stock bajo.
      <a routerLink="/inventario">Revisar inventario →</a>
    </div>

    <div class="tarjeta vacia">
      <h3>Todo listo para empezar</h3>
      <p>Ventas, Inventario, Clientes, Compras y proveedores, Finanzas y Reportes ya están disponibles.
        <a routerLink="/finanzas">Abrir la caja del día →</a></p>
    </div>
  `,
})
export class PanelComponent implements OnInit {
  private api = inject(ApiService);

  nombre = '';
  kpis: Kpis = { ventas_hoy: 0, productos: 0, clientes: 0, por_cobrar: 0 };

  async ngOnInit() {
    try {
      const data  = await firstValueFrom(this.api.getPanel());
      this.nombre = data.nombre;
      this.kpis   = data.kpis;
    } catch { /* el layout ya maneja la redirección en error 401 */ }
  }
}
