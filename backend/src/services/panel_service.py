"""Datos del panel principal: módulos visibles según el rol y KPIs.

Trasladado desde panel_indicadores.calcular_kpis y la lógica del endpoint
/api/panel de app.py. KPIs: ventas activas de hoy, productos activos, clientes
activos, saldo por cobrar, saldo por pagar a proveedores y productos con stock bajo.
"""
from src.repository import panel_repository as repo
from src.repository.base_repository import cursor
from src.schemas.panel_schema import MODULO_USUARIOS, MODULOS, MODULOS_VALIDOS
from src.schemas.usuario_schema import ROL_ADMIN, nombre_rol
from src.services import clientes_service, finanzas_service, inventario_service
from src.services.usuarios_service import rol_de_usuario


def calcular_kpis(cur) -> dict:
    return {
        "ventas_hoy": repo.total_ventas_hoy(cur),
        "productos": repo.contar_productos_activos(cur),
        "clientes": repo.contar_clientes_activos(cur),
        "por_cobrar": clientes_service.saldo_total_por_cobrar(cur),
        "por_pagar": finanzas_service.total_por_pagar(cur),
        "stock_bajo": inventario_service.contar_stock_bajo(cur),
    }


def datos_panel(usuario_id: int) -> dict:
    """Rol vigente (leído de la BD), módulos visibles y KPIs."""
    info = rol_de_usuario(usuario_id) or {}
    rol  = info.get("rol")
    modulos = MODULOS + ([MODULO_USUARIOS] if rol == ROL_ADMIN else [])
    return {
        "rol":        rol,
        "rol_nombre": nombre_rol(rol),
        "modulos":    modulos,
        "kpis":       calcular_kpis(cursor()),
    }


def modulo_placeholder(nombre: str) -> dict | None:
    """Respuesta 'próximamente' de un módulo no implementado; None si no existe."""
    if nombre not in MODULOS_VALIDOS:
        return None
    titulos = {m["clave"]: m["nombre"] for m in MODULOS}
    return {
        "clave":      nombre,
        "titulo":     titulos.get(nombre, nombre),
        "disponible": False,
        "mensaje":    "Este módulo estará disponible próximamente.",
    }
