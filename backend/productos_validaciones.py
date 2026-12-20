"""Validaciones de entrada para productos y categorías (Gestión de inventario).

Responsabilidad: verificar nombre, precio, stock, categoría, código y stock
mínimo antes de llegar a la lógica de negocio. No consulta BD; la existencia
de la categoría la comprueba productos_categorias.categoria_existe().

Cada validador devuelve (error, datos_limpios): si error no es None, no se guarda.
"""
import re

from validaciones_comunes import es_entero, es_numero, texto, validar_largo

_RE_CODIGO = re.compile(r"^[A-Za-z0-9._-]{1,30}$")
PRECIO_MAXIMO = 99_999_999.99   # límite de NUMERIC(10,2)


def validar_producto(data: dict, parcial: bool = False) -> tuple[str | None, dict]:
    """
    Valida los datos de un producto.
    parcial=False → creación (nombre, precio_unitario y categoria obligatorios).
    parcial=True  → edición (sólo se validan los campos presentes).
    """
    limpio: dict = {}

    def presente(campo: str) -> bool:
        return not parcial or campo in data

    if presente("nombre"):
        nombre = texto(data, "nombre")
        err = validar_largo(nombre, "nombre", 120, obligatorio=True)
        if err:
            return err, {}
        limpio["nombre"] = nombre

    if "codigo" in data:
        codigo = texto(data, "codigo")
        if codigo and not _RE_CODIGO.match(codigo):
            return "El código sólo admite letras, números, '.', '_' o '-' (máx. 30).", {}
        if codigo:
            limpio["codigo"] = codigo
        elif parcial:
            return "El código no puede quedar vacío.", {}

    if presente("precio_unitario"):
        precio = data.get("precio_unitario")
        if not es_numero(precio) or precio <= 0:
            return "El precio debe ser un número mayor a 0.", {}
        if precio > PRECIO_MAXIMO:
            return "El precio excede el máximo permitido.", {}
        limpio["precio_unitario"] = round(float(precio), 2)

    if presente("categoria"):
        categoria = texto(data, "categoria")
        err = validar_largo(categoria, "categoria", 60, obligatorio=True)
        if err:
            return err, {}
        limpio["categoria"] = categoria

    if "descripcion" in data:
        descripcion = texto(data, "descripcion")
        err = validar_largo(descripcion, "descripcion", 500)
        if err:
            return err, {}
        limpio["descripcion"] = descripcion

    if "stock" in data or not parcial:
        stock = data.get("stock", 0)
        if not es_entero(stock) or stock < 0:
            return "El stock debe ser un número entero mayor o igual a 0.", {}
        limpio["stock"] = int(stock)

    if "stock_minimo" in data:
        minimo = data.get("stock_minimo")
        if minimo is None or minimo == "":
            limpio["stock_minimo"] = None          # usar umbral global
        elif not es_entero(minimo) or minimo < 0:
            return "El stock mínimo debe ser un entero mayor o igual a 0.", {}
        else:
            limpio["stock_minimo"] = int(minimo)

    if parcial and not limpio:
        return "No se enviaron campos para actualizar.", {}

    return None, limpio


def validar_categoria(data: dict) -> tuple[str | None, dict]:
    nombre = texto(data, "nombre")
    err = validar_largo(nombre, "nombre", 60, obligatorio=True)
    if err:
        return err, {}
    descripcion = texto(data, "descripcion")
    err = validar_largo(descripcion, "descripcion", 200)
    if err:
        return err, {}
    return None, {"nombre": nombre, "descripcion": descripcion}
