"""Capa de seguridad: decoradores de acceso y respuestas de error uniformes.

La verificación CSRF global y la configuración de cookies siguen en app.py;
el token CSRF y el rate limiting en auth_seguridad.py (se trasladan aquí al
replicar el módulo de autenticación).
"""
