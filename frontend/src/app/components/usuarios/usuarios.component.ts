import { Component, OnInit, inject } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { UsuariosService } from '../../services/usuarios.service';
import { ClaveRol, EstadoCuenta, RolCatalogo, UsuarioCuenta } from '../../models/auth.models';

/**
 * Usuarios y roles (sólo Administrador).
 *
 * Responsabilidad: listar las cuentas (pendientes primero), aprobarlas
 * asignando un rol y activar/desactivar cuentas. El backend impide que un
 * administrador cambie su propio rol o estado.
 */
@Component({
  selector: 'app-usuarios',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="m-tabs" role="tablist" aria-label="Filtrar cuentas">
      <button class="m-tab" role="tab" [class.activo]="filtro === 'pendiente'" [attr.aria-selected]="filtro === 'pendiente'"
              (click)="cambiarFiltro('pendiente')">
        Pendientes <span class="m-insignia" *ngIf="pendientes > 0">{{ pendientes }}</span>
      </button>
      <button class="m-tab" role="tab" [class.activo]="filtro === undefined" [attr.aria-selected]="filtro === undefined"
              (click)="cambiarFiltro(undefined)">Todas las cuentas</button>
    </div>

    <div class="alerta alerta-error" role="alert" *ngIf="error">{{ error }}</div>
    <div class="alerta alerta-ok" role="status" *ngIf="exito">{{ exito }}</div>

    <div class="m-tarjeta m-tabla-envoltura">
      <table class="m-tabla">
        <caption class="solo-lectores">Cuentas de usuario</caption>
        <thead>
          <tr><th>Nombre</th><th>Usuario</th><th>Correo</th><th>Solicita</th><th>Estado</th><th>Rol asignado</th><th>Acciones</th></tr>
        </thead>
        <tbody>
          <tr *ngFor="let u of usuarios" [class.m-inactivo]="u.estado === 'inactivo'">
            <td>{{ u.nombre }} <span class="m-etiqueta m-neutro" *ngIf="u.id === yo">Tú</span></td>
            <td>{{ u.usuario }}</td>
            <td>{{ u.email || '—' }}</td>
            <td>{{ nombreRol(u.rol_solicitado) }}</td>
            <td><span class="m-etiqueta" [ngClass]="claseEstado(u.estado)">{{ u.estado }}</span></td>
            <td>
              <label class="solo-lectores" [for]="'rol-' + u.id">Rol para {{ u.nombre }}</label>
              <select [id]="'rol-' + u.id" [(ngModel)]="seleccion[u.id]" [disabled]="u.id === yo || ocupado === u.id"
                      class="m-select">
                <option [ngValue]="undefined" disabled>Elige un rol</option>
                <option *ngFor="let r of roles" [ngValue]="r.clave">{{ r.nombre }}</option>
              </select>
            </td>
            <td class="m-nowrap">
              <ng-container *ngIf="u.id !== yo">
                <button class="m-btn m-btn-primario m-btn-sm" (click)="asignar(u)"
                        [disabled]="!seleccion[u.id] || ocupado === u.id || (seleccion[u.id] === u.rol && u.estado === 'activo')">
                  {{ u.estado === 'pendiente' ? 'Aprobar' : 'Guardar rol' }}
                </button>
                <button class="m-btn m-btn-peligro m-btn-sm" *ngIf="u.estado === 'activo'"
                        (click)="estado(u, 'inactivo')" [disabled]="ocupado === u.id">Desactivar</button>
                <button class="m-btn m-btn-secundario m-btn-sm" *ngIf="u.estado === 'inactivo' && u.rol"
                        (click)="estado(u, 'activo')" [disabled]="ocupado === u.id">Reactivar</button>
              </ng-container>
            </td>
          </tr>
          <tr *ngIf="!cargando && usuarios.length === 0">
            <td colspan="7" class="m-vacio">{{ filtro === 'pendiente' ? 'No hay cuentas pendientes de aprobación.' : 'No hay cuentas.' }}</td>
          </tr>
        </tbody>
      </table>
    </div>
  `,
  styles: [`.m-select{padding:.35rem .5rem;border:1px solid var(--borde);border-radius:6px;font:inherit;font-size:.85rem;background:#fff}
            .solo-lectores{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap}`],
})
export class UsuariosComponent implements OnInit {
  private svc = inject(UsuariosService);

  usuarios: UsuarioCuenta[] = [];
  roles: RolCatalogo[] = [];
  seleccion: Record<number, ClaveRol | undefined> = {};
  filtro: EstadoCuenta | undefined = 'pendiente';
  pendientes = 0;
  yo = 0;
  cargando = false;
  ocupado: number | null = null;
  error = '';
  exito = '';

  async ngOnInit() {
    try { this.roles = await firstValueFrom(this.svc.roles()); } catch { /* se informa al cargar */ }
    await this.cargar();
  }

  nombreRol(clave: string | null): string {
    return this.roles.find((r) => r.clave === clave)?.nombre ?? '—';
  }

  claseEstado(estado: EstadoCuenta): string {
    return { pendiente: 'm-aviso', activo: 'm-ok', inactivo: 'm-neutro' }[estado];
  }

  async cambiarFiltro(filtro: EstadoCuenta | undefined) {
    this.filtro = filtro;
    await this.cargar();
  }

  async cargar() {
    this.cargando = true;
    this.error = '';
    try {
      const todos = await firstValueFrom(this.svc.listar());
      this.yo = todos.yo;
      this.pendientes = todos.usuarios.filter((u) => u.estado === 'pendiente').length;
      this.usuarios = this.filtro ? todos.usuarios.filter((u) => u.estado === this.filtro) : todos.usuarios;
      this.seleccion = {};
      for (const u of this.usuarios) this.seleccion[u.id] = u.rol ?? u.rol_solicitado ?? undefined;
    } catch (err: any) {
      this.error = err?.error?.error || 'No se pudieron cargar las cuentas.';
    } finally {
      this.cargando = false;
    }
  }

  async asignar(u: UsuarioCuenta) {
    const rol = this.seleccion[u.id];
    if (!rol) return;
    await this.ejecutar(u, () => firstValueFrom(this.svc.asignarRol(u.id, rol)),
      `${u.nombre} ahora es ${this.nombreRol(rol)} y ya puede iniciar sesión.`);
  }

  async estado(u: UsuarioCuenta, estado: 'activo' | 'inactivo') {
    await this.ejecutar(u, () => firstValueFrom(this.svc.cambiarEstado(u.id, estado)),
      estado === 'activo' ? `Cuenta de ${u.nombre} reactivada.` : `Cuenta de ${u.nombre} desactivada.`);
  }

  private async ejecutar(u: UsuarioCuenta, accion: () => Promise<unknown>, mensaje: string) {
    this.ocupado = u.id;
    this.error = '';
    this.exito = '';
    try {
      await accion();
      this.exito = mensaje;
      await this.cargar();
    } catch (err: any) {
      this.error = err?.error?.error || 'No se pudo completar la acción.';
    } finally {
      this.ocupado = null;
    }
  }
}
