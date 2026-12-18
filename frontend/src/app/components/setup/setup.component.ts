import { Component, OnInit, inject } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-setup',
  standalone: true,
  imports: [FormsModule, CommonModule],
  template: `
    <main class="auth-tarjeta">
      <div class="marca">
        <div class="logo">G</div>
        <div><h1>Gestor</h1><p>Configuración inicial</p></div>
      </div>
      <h2>Crea tu cuenta de administrador</h2>
      <p class="ayuda">Esta pantalla solo aparece una vez. Después, el sistema pedirá iniciar sesión.</p>

      <div *ngIf="mensaje" class="alerta"
           [class.alerta-error]="tipo === 'error'"
           [class.alerta-ok]="tipo === 'ok'">
        {{ mensaje }}
      </div>

      <form (ngSubmit)="enviar()" #f="ngForm">
        <label>Tu nombre
          <input name="nombre" [(ngModel)]="form.nombre" required autofocus>
        </label>
        <label>Usuario
          <input name="usuario" [(ngModel)]="form.usuario" required autocomplete="username">
        </label>
        <label>Contraseña (mín. 8 caracteres)
          <input name="password" type="password" [(ngModel)]="form.password"
                 minlength="8" required autocomplete="new-password">
        </label>
        <label>Repite la contraseña
          <input name="password2" type="password" [(ngModel)]="form.password2"
                 minlength="8" required autocomplete="new-password">
        </label>
        <button type="submit" class="btn btn-primario" [disabled]="cargando">
          {{ cargando ? 'Creando cuenta...' : 'Crear cuenta' }}
        </button>
      </form>
    </main>
  `,
})
export class SetupComponent implements OnInit {
  private api    = inject(ApiService);
  private router = inject(Router);

  form     = { nombre: '', usuario: '', password: '', password2: '' };
  mensaje  = '';
  tipo     = '';
  cargando = false;

  async ngOnInit() {
    await firstValueFrom(this.api.getEstado());
  }

  async enviar() {
    this.cargando = true;
    this.mensaje  = '';
    try {
      await firstValueFrom(
        this.api.setup(this.form.nombre, this.form.usuario, this.form.password, this.form.password2)
      );
      this.tipo    = 'ok';
      this.mensaje = 'Cuenta creada. Redirigiendo al login...';
      this.api.invalidarCache();
      setTimeout(() => this.router.navigate(['/login']), 1500);
    } catch (err: any) {
      this.tipo    = 'error';
      this.mensaje = err.error?.error || 'Error al crear la cuenta.';
    } finally {
      this.cargando = false;
    }
  }
}
