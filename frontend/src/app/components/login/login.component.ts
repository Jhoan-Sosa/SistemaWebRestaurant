import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [FormsModule, CommonModule],
  template: `
    <main class="auth-tarjeta">
      <div class="marca">
        <div class="logo">G</div>
        <div><h1>Gestor</h1><p>Administración para tu negocio</p></div>
      </div>
      <h2>Iniciar sesión</h2>

      <div *ngIf="mensaje" class="alerta"
           [class.alerta-error]="tipo === 'error'"
           [class.alerta-ok]="tipo === 'ok'">
        {{ mensaje }}
      </div>

      <form (ngSubmit)="enviar()" #f="ngForm">
        <label>Usuario
          <input name="usuario" [(ngModel)]="form.usuario"
                 required autofocus autocomplete="username">
        </label>
        <label>Contraseña
          <input name="password" type="password" [(ngModel)]="form.password"
                 required autocomplete="current-password">
        </label>
        <label class="check">
          <input type="checkbox" name="recordar" [(ngModel)]="form.recordar">
          Mantener sesión iniciada
        </label>
        <button type="submit" class="btn btn-primario" [disabled]="cargando">
          {{ cargando ? 'Entrando...' : 'Entrar' }}
        </button>
      </form>
    </main>
  `,
})
export class LoginComponent implements OnInit {
  private api    = inject(ApiService);
  private router = inject(Router);

  form     = { usuario: '', password: '', recordar: false };
  mensaje  = '';
  tipo     = '';
  cargando = false;

  async ngOnInit() {
    // Obtiene el token CSRF antes de que el usuario pueda enviar el form
    await firstValueFrom(this.api.getEstado());
  }

  async enviar() {
    this.cargando = true;
    this.mensaje  = '';
    try {
      await firstValueFrom(
        this.api.login(this.form.usuario, this.form.password, this.form.recordar)
      );
      this.router.navigate(['/panel']);
    } catch (err: any) {
      this.tipo    = 'error';
      this.mensaje = err.error?.error || 'Error al iniciar sesión.';
    } finally {
      this.cargando = false;
    }
  }
}
