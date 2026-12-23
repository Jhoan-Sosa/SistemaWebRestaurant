import { Component, ElementRef, OnInit, inject } from '@angular/core';
import {
  AbstractControl, FormBuilder, ReactiveFormsModule, ValidationErrors, ValidatorFn, Validators,
} from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { AuthService } from '../../services/auth.service';
import { ClaveRol, ErrorApi, RolCatalogo } from '../../models/auth.models';
import { AccesoMarcoComponent } from '../acceso-marco/acceso-marco.component';
import { IconoComponent } from '../iconos/icono.component';

/** Mismas reglas que backend/auth_validaciones_registro.py. */
const RE_NOMBRE  = /^[\p{L} '.-]+$/u;
const RE_USUARIO = /^[a-z][a-z0-9._-]{2,29}$/;
const RE_EMAIL   = /^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$/;

type Campo = 'nombre' | 'usuario' | 'email' | 'rol_solicitado' | 'password' | 'password2';

const usuarioValido: ValidatorFn = (c) =>
  c.value && !RE_USUARIO.test(String(c.value).toLowerCase()) ? { formatoUsuario: true } : null;

const claveCombinada: ValidatorFn = (c) =>
  c.value && !(/\p{L}/u.test(c.value) && /\d/.test(c.value)) ? { combinacion: true } : null;

/** Validaciones que dependen de dos campos (se aplican al grupo). */
const reglasCruzadas: ValidatorFn = (g: AbstractControl): ValidationErrors | null => {
  const usuario = String(g.get('usuario')?.value ?? '').toLowerCase();
  const clave   = String(g.get('password')?.value ?? '');
  const clave2  = String(g.get('password2')?.value ?? '');
  const errores: ValidationErrors = {};
  if (usuario.length >= 3 && clave.toLowerCase().includes(usuario)) errores['claveConUsuario'] = true;
  if (clave2 && clave !== clave2) errores['noCoinciden'] = true;
  return Object.keys(errores).length ? errores : null;
};

/**
 * Formulario "Crear cuenta" (registro desde la pantalla de login).
 *
 * Responsabilidad: recoger y validar los datos mínimos de la cuenta, mostrar
 * los errores por campo (de frontend y de backend) y, al terminar, volver al
 * login indicando si la cuenta ya puede entrar o espera aprobación.
 */
@Component({
  selector: 'app-registro',
  standalone: true,
  imports: [ReactiveFormsModule, RouterLink, AccesoMarcoComponent, IconoComponent],
  templateUrl: './registro.component.html',
  styleUrl: './registro.component.scss',
})
export class RegistroComponent implements OnInit {
  private auth   = inject(AuthService);
  private router = inject(Router);
  private host   = inject(ElementRef<HTMLElement>);
  private fb     = inject(FormBuilder);

  form = this.fb.nonNullable.group({
    nombre:         ['', [Validators.required, Validators.minLength(2), Validators.maxLength(80), Validators.pattern(RE_NOMBRE)]],
    usuario:        ['', [Validators.required, usuarioValido]],
    email:          ['', [Validators.required, Validators.maxLength(120), Validators.pattern(RE_EMAIL)]],
    rol_solicitado: ['' as ClaveRol | ''],
    password:       ['', [Validators.required, Validators.minLength(8), Validators.maxLength(128), claveCombinada]],
    password2:      ['', [Validators.required]],
  }, { validators: reglasCruzadas });

  roles: RolCatalogo[] = [];
  verClave  = false;
  enviado   = false;
  cargando  = false;
  errorGeneral = '';

  async ngOnInit() {
    try { await firstValueFrom(this.auth.estado()); } catch { /* se reintenta al enviar */ }
    try { this.roles = await firstValueFrom(this.auth.rolesSolicitables()); } catch { this.roles = []; }
  }

  get descripcionRol(): string {
    const clave = this.form.controls.rol_solicitado.value;
    const rol = this.roles.find((r) => r.clave === clave);
    return rol ? `${rol.descripcion} El rol final lo asigna un administrador.`
               : 'El administrador decidirá qué rol asignarte.';
  }

  /** Requisitos visibles de la contraseña (se marcan mientras se escribe). */
  get requisitos(): { texto: string; ok: boolean }[] {
    const clave = this.form.controls.password.value;
    const usuario = this.form.controls.usuario.value.toLowerCase();
    return [
      { texto: 'Al menos 8 caracteres', ok: clave.length >= 8 },
      { texto: 'Combina letras y números', ok: /\p{L}/u.test(clave) && /\d/.test(clave) },
      { texto: 'No contiene tu usuario', ok: !!clave && !(usuario.length >= 3 && clave.toLowerCase().includes(usuario)) },
    ];
  }

  /** Mensaje de error del campo, o null si es válido o aún no se tocó. */
  error(campo: Campo): string | null {
    const c = this.form.controls[campo];
    if (!(c.touched || this.enviado)) return null;
    const e = c.errors ?? {};
    if (e['servidor']) return e['servidor'];
    switch (campo) {
      case 'nombre':
        if (e['required']) return 'Ingresa tu nombre.';
        if (e['minlength'] || e['maxlength']) return 'El nombre debe tener entre 2 y 80 caracteres.';
        if (e['pattern']) return 'Usa sólo letras, espacios, apóstrofos, puntos o guiones.';
        return null;
      case 'usuario':
        if (e['required']) return 'Elige un nombre de usuario.';
        if (e['formatoUsuario']) return 'De 3 a 30 caracteres; empieza con letra y usa letras, números, punto, guion o guion bajo.';
        return null;
      case 'email':
        if (e['required']) return 'Ingresa tu correo electrónico.';
        if (e['pattern'] || e['maxlength']) return 'Escribe un correo válido, por ejemplo nombre@dominio.com.';
        return null;
      case 'password':
        if (e['required']) return 'Crea una contraseña.';
        if (e['minlength']) return 'La contraseña debe tener al menos 8 caracteres.';
        if (e['maxlength']) return 'La contraseña no puede superar 128 caracteres.';
        if (e['combinacion']) return 'La contraseña debe combinar letras y números.';
        if (this.form.hasError('claveConUsuario')) return 'La contraseña no puede contener tu nombre de usuario.';
        return null;
      case 'password2':
        if (e['required']) return 'Confirma tu contraseña.';
        if (this.form.hasError('noCoinciden')) return 'Las contraseñas no coinciden.';
        return null;
      default:
        return null;
    }
  }

  async enviar() {
    this.enviado = true;
    this.errorGeneral = '';
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      this.enfocarPrimerError();
      return;
    }
    this.cargando = true;
    const datos = this.form.getRawValue();
    try {
      await firstValueFrom(this.auth.estado());
      const r = await firstValueFrom(this.auth.registro({
        ...datos,
        nombre:  datos.nombre.trim(),
        usuario: datos.usuario.trim().toLowerCase(),
        email:   datos.email.trim().toLowerCase(),
      }));
      this.router.navigate(['/login'], {
        queryParams: { registrado: r.usuario, pendiente: r.requiere_aprobacion ? 1 : 0 },
      });
    } catch (err: any) {
      const cuerpo: ErrorApi = err?.error ?? {};
      for (const [campo, mensaje] of Object.entries(cuerpo.campos ?? {})) {
        this.form.get(campo)?.setErrors({ servidor: mensaje });
      }
      this.errorGeneral = cuerpo.error || 'No se pudo crear la cuenta. Revisa tu conexión e inténtalo de nuevo.';
      this.enfocarPrimerError();
    } finally {
      this.cargando = false;
    }
  }

  private enfocarPrimerError() {
    setTimeout(() => this.host.nativeElement.querySelector('[aria-invalid="true"]')?.focus());
  }
}
