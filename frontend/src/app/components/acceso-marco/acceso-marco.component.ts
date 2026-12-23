import { Component, Input } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { IconoComponent } from '../iconos/icono.component';

/**
 * Marco común de las pantallas de acceso (login y registro).
 *
 * Responsabilidad: panel de marca (escritorio), logo (móvil) y las pestañas
 * "Iniciar sesión" / "Crear cuenta". El formulario se proyecta con <ng-content>.
 * Las pestañas son enlaces de navegación (cada pantalla tiene su URL) y la
 * activa se anuncia con aria-current="page".
 */
@Component({
  selector: 'app-acceso-marco',
  standalone: true,
  imports: [RouterLink, RouterLinkActive, IconoComponent],
  template: `
    <div class="acceso">
      <aside class="acceso-marca" aria-label="Presentación del sistema">
        <span class="acceso-logo">
          <span class="acceso-logo-icono"><app-icono nombre="utensilios" [tamano]="22" /></span>
          Gestor
        </span>
        <div>
          <h2>Administra tu restaurante desde un solo lugar</h2>
          <p>Ventas, inventario, compras, finanzas y reportes con acceso según el rol de cada persona.</p>
          <ul class="acceso-beneficios">
            <li><app-icono nombre="caja" [tamano]="22" /> Inventario y compras al día</li>
            <li><app-icono nombre="grafico" [tamano]="22" /> Reportes de ventas e ingresos</li>
            <li><app-icono nombre="escudo" [tamano]="22" /> Cuentas protegidas y roles definidos</li>
          </ul>
        </div>
        <p class="acceso-pie">Las cuentas nuevas se activan cuando un administrador les asigna un rol.</p>
      </aside>

      <div class="acceso-contenido">
        <span class="acceso-logo acceso-logo-movil">
          <span class="acceso-logo-icono"><app-icono nombre="utensilios" [tamano]="22" /></span>
          Gestor
        </span>
        <main class="acceso-tarjeta" [class.acceso-tarjeta-ancha]="ancha">
          <nav class="acceso-pestanas" aria-label="Acceso al sistema">
            <a routerLink="/login" routerLinkActive="activa" ariaCurrentWhenActive="page">
              <app-icono nombre="entrar" [tamano]="18" /> Iniciar sesión
            </a>
            <a routerLink="/registro" routerLinkActive="activa" ariaCurrentWhenActive="page">
              <app-icono nombre="usuario-mas" [tamano]="18" /> Crear cuenta
            </a>
          </nav>
          <ng-content />
        </main>
      </div>
    </div>
  `,
})
export class AccesoMarcoComponent {
  /** Tarjeta más ancha (formulario de registro en dos columnas). */
  @Input() ancha = false;
}
