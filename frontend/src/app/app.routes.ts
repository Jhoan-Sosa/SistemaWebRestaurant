import { Routes } from '@angular/router';
import { adminGuard, authGuard, noAuthGuard, setupGuard } from './guards/auth.guard';
import { LoginComponent }   from './components/login/login.component';
import { SetupComponent }   from './components/setup/setup.component';
import { RegistroComponent } from './components/registro/registro.component';
import { LayoutComponent }  from './components/layout/layout.component';
import { PanelComponent }   from './components/panel/panel.component';
import { ModuloComponent }  from './components/modulo/modulo.component';
import { VentasComponent }  from './components/ventas/ventas.component';
import { InventarioComponent } from './components/inventario/inventario.component';
import { ClientesComponent }   from './components/clientes/clientes.component';

export const routes: Routes = [
  // El sistema siempre arranca en el login (noAuthGuard envía a /setup si no hay
  // usuarios y a /panel si ya hay sesión).
  { path: '', redirectTo: 'login', pathMatch: 'full' },

  // Sin autenticación
  { path: 'setup', component: SetupComponent, canActivate: [setupGuard] },
  { path: 'login', component: LoginComponent, canActivate: [noAuthGuard] },
  { path: 'registro', component: RegistroComponent, canActivate: [noAuthGuard] }, // Crear cuenta

  // Rutas protegidas (dentro del layout con sidebar)
  {
    path: '',
    component: LayoutComponent,
    canActivate: [authGuard],
    children: [
      { path: 'panel',          component: PanelComponent  },
      { path: 'ventas',         component: VentasComponent },   // RF-05
      { path: 'inventario',     component: InventarioComponent }, // Inventario y productos
      { path: 'clientes',       component: ClientesComponent },   // RF-07
      // Carga diferida (lazy): mantiene el bundle inicial dentro del presupuesto
      { path: 'compras',  loadComponent: () => import('./components/compras/compras.component').then(m => m.ComprasComponent) },    // Compras y proveedores
      { path: 'finanzas', loadComponent: () => import('./components/finanzas/finanzas.component').then(m => m.FinanzasComponent) }, // RF-09
      { path: 'reportes', loadComponent: () => import('./components/reportes/reportes.component').then(m => m.ReportesComponent) }, // RF-10
      { path: 'usuarios', canActivate: [adminGuard], loadComponent: () => import('./components/usuarios/usuarios.component').then(m => m.UsuariosComponent) }, // Sólo Administrador
      { path: 'modulo/:nombre', component: ModuloComponent },
    ],
  },

  { path: '**', redirectTo: 'login' },
];
