"""Backend del ERP organizado por capas (patrón de HaruNikkeiApp_Backend, adaptado a Flask).

  apis/        → Blueprints con los endpoints HTTP. No tocan la BD.
  services/    → Lógica de negocio y transacciones (API → service → repository).
  repository/  → Acceso a datos: SQL y conexión.
  schemas/     → Validación de entrada y constantes de dominio.
  security/    → Autenticación de endpoints y traducción uniforme de errores.

Migración en curso: el módulo de ventas (piloto) ya vive aquí; el resto de
módulos sigue en archivos planos en backend/ hasta replicar la estructura.
"""
