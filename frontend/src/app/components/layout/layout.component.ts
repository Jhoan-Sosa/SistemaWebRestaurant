import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink, RouterLinkActive, RouterOutlet, Router, ActivatedRoute } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService, Modulo } from '../../services/api.service';

@Component({
  selector: 'app-layout',
  standalone: true,
  imports: [CommonModule, RouterLink, RouterLinkActive, RouterOutlet],
  template: `
    <div class="layout">
      <!-- Barra lateral -->
      <aside class="lateral">
        <div class="marca marca-chica">
          <div class="logo">G</div>
          <strong>Gestor</strong>
        </div>
        <nav>
          <a *ngFor="let m of modulos"
             [routerLink]="rutaModulo(m.clave)"
             routerLinkActive="activo"
             [routerLinkActiveOptions]="{ exact: m.clave === 'panel' }">
            <svg viewBox="0 0 24 24"><path [attr.d]="m.icono"/></svg>
            {{ m.nombre }}
          </a>
        </nav>
      </aside>

      <!-- Área principal -->
      <div class="principal">
        <header class="barra">
          <h1>{{ tituloActual }}</h1>
          <div class="usuario">
            <span>{{ nombreUsuario }}</span>
            <span class="m-etiqueta m-neutro" *ngIf="rolUsuario">{{ rolUsuario }}</span>
            <button class="btn btn-secundario" (click)="cerrarSesion()">
              Cerrar sesión
            </button>
          </div>
        </header>
        <section class="zona">
          <router-outlet />
        </section>
      </div>
    </div>
  `,
})
export class LayoutComponent implements OnInit {
  private api    = inject(ApiService);
  private router = inject(Router);
  private route  = inject(ActivatedRoute);

  modulos: Modulo[] = [];
  nombreUsuario     = '';
  rolUsuario        = '';

  /** Módulos con componente propio; el resto usa el placeholder /modulo/:nombre. */
  private readonly implementados = ['panel', 'ventas', 'inventario', 'clientes', 'compras', 'finanzas', 'reportes', 'usuarios'];

  rutaModulo(clave: string): string[] {
    return this.implementados.includes(clave) ? ['/' + clave] : ['/modulo', clave];
  }

  get tituloActual(): string {
    const url = this.router.url;
    const propio = this.implementados.find(c => url.startsWith('/' + c));
    if (propio) return this.modulos.find(m => m.clave === propio)?.nombre ?? propio;
    const match = url.match(/\/modulo\/([^/?]+)/);
    if (match) return this.modulos.find(m => m.clave === match![1])?.nombre ?? match![1];
    return 'Panel';
  }

  async ngOnInit() {
    try {
      const panel = await firstValueFrom(this.api.getPanel());
      this.modulos       = panel.modulos;
      this.nombreUsuario = panel.nombre;
      this.rolUsuario    = panel.rol_nombre ?? '';
    } catch {
      this.router.navigate(['/login']);
    }
  }

  async cerrarSesion() {
    try {
      await firstValueFrom(this.api.logout());
    } finally {
      this.router.navigate(['/login']);
    }
  }
}
