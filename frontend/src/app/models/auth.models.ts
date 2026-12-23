/** Tipos del flujo de autenticación: registro, roles y gestión de usuarios. */

export type ClaveRol = 'administrador' | 'gerente' | 'cajero' | 'almacenista' | 'contador';
export type EstadoCuenta = 'pendiente' | 'activo' | 'inactivo';

export interface RolCatalogo {
  clave: ClaveRol;
  nombre: string;
  descripcion: string;
}

export interface RegistroDatos {
  nombre: string;
  usuario: string;
  email: string;
  password: string;
  password2: string;
  rol_solicitado: ClaveRol | '';
}

export interface RegistroRespuesta {
  ok: boolean;
  id: number;
  usuario: string;
  rol: ClaveRol | null;
  estado: EstadoCuenta;
  requiere_aprobacion: boolean;
  mensaje: string;
}

/** Cuerpo de error del backend: `campos` trae los errores por input (422/409). */
export interface ErrorApi {
  error?: string;
  code?: string;
  campos?: Record<string, string>;
}

export interface UsuarioCuenta {
  id: number;
  usuario: string;
  nombre: string;
  email: string | null;
  rol: ClaveRol | null;
  rol_solicitado: ClaveRol | null;
  estado: EstadoCuenta;
  creado_en: string;
  ultimo_acceso: string | null;
}
