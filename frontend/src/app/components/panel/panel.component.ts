import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';

interface Kpis {
  ventas_hoy: number;
  productos:  number;
  clientes:   number;
  por_cobrar: number;
}

@Component({
  selector: 'app-panel',
  standalone: true,
  imports: [CommonModule],
  template: `
    <p class="saludo">Hola, {{ nombre }}. Este es el resumen de tu negocio.</p>

    <div class="kpis">
      <div class="kpi">
        <span>Ventas de hoy</span>
        <strong>{{ kpis.ventas_hoy | currency:'$':'symbol':'1.0-0' }}</strong>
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
        <strong>{{ kpis.por_cobrar | currency:'$':'symbol':'1.0-0' }}</strong>
      </div>
    </div>

    <div class="tarjeta vacia">
      <h3>Todo listo para empezar</h3>
      <p>Los módulos del menú lateral se irán activando a medida que los construyamos.</p>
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
