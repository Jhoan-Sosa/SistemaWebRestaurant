import { Component, ElementRef, OnInit, inject } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { AuthService } from '../../services/auth.service';
import { ErrorApi } from '../../models/auth.models';
import { AccesoMarcoComponent } from '../acceso-marco/acceso-marco.component';
import { IconoComponent } from '../iconos/icono.component';

type TipoAviso = 'error' | 'ok' | 'info';

/**
 * Pantalla de inicio de sesión (punto de entrada del sistema).
 *
 * Responsabilidad: autenticar con usuario y contraseña (mismo endpoint y
 * misma lógica que antes) y ofrecer el acceso a "Crear cuenta o registrarse".
 * Si viene de un registro (?registrado=usuario) precarga el usuario y muestra
 * si la cuenta ya puede entrar o queda pendiente de aprobación.
 */
@Component({
  selector: 'app-login',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, AccesoMarcoComponent, IconoComponent],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss',
})
export class LoginComponent implements OnInit {
  private auth   = inject(AuthService);
  private router = inject(Router);
  private route  = inject(ActivatedRoute);
  private host   = inject(ElementRef<HTMLElement>);
  private fb     = inject(FormBuilder);

  form = this.fb.nonNullable.group({
    usuario:  ['', [Validators.required]],
    password: ['', [Validators.required]],
    recordar: [false],
  });

  verClave  = false;
  enviado   = false;
  cargando  = false;
  aviso: { tipo: TipoAviso; titulo: string; texto: string } | null = null;

  async ngOnInit() {
    const registrado = this.route.snapshot.queryParamMap.get('registrado');
    if (registrado) {
      this.form.controls.usuario.setValue(registrado);
      const pendiente = this.route.snapshot.queryParamMap.get('pendiente') === '1';
      this.aviso = pendiente
        ? { tipo: 'info', titulo: 'Cuenta creada',
            texto: 'Podrás iniciar sesión cuando un administrador te asigne un rol.' }
        : { tipo: 'ok', titulo: 'Cuenta creada',
            texto: 'Ya puedes iniciar sesión con tu nueva contraseña.' };
    }
    // Obtiene el token CSRF antes de que el usuario pueda enviar el form
    try { await firstValueFrom(this.auth.estado()); } catch { /* se reintenta al enviar */ }
  }

  invalido(campo: 'usuario' | 'password'): boolean {
    const c = this.form.controls[campo];
    return c.invalid && (c.touched || this.enviado);
  }

  async enviar() {
    this.enviado = true;
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.enfocarPrimerError();
      return;
    }
    this.cargando = true;
    this.aviso    = null;
    const { usuario, password, recordar } = this.form.getRawValue();
    try {
      await firstValueFrom(this.auth.estado());
      await firstValueFrom(this.auth.login(usuario, password, recordar));
      this.router.navigate(['/panel']);
    } catch (err: any) {
      const cuerpo: ErrorApi = err?.error ?? {};
      const titulos: Record<string, string> = {
        CUENTA_PENDIENTE: 'Cuenta pendiente de aprobación',
        CUENTA_INACTIVA:  'Cuenta desactivada',
      };
      this.aviso = {
        tipo: cuerpo.code === 'CUENTA_PENDIENTE' ? 'info' : 'error',
        titulo: titulos[cuerpo.code ?? ''] ?? 'No se pudo iniciar sesión',
        texto: cuerpo.error || 'Revisa tu conexión e inténtalo de nuevo.',
      };
      if (err?.status === 401) this.form.controls.password.reset();
    } finally {
      this.cargando = false;
    }
  }

  private enfocarPrimerError() {
    setTimeout(() => this.host.nativeElement.querySelector('[aria-invalid="true"]')?.focus());
  }
}
