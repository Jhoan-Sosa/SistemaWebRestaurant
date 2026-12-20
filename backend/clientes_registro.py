"""Registro de clientes con datos de contacto (RF-07).

Responsabilidad: insertar un cliente ya validado (clientes_validaciones).
Traduce la violación del índice único de documento a un mensaje claro.
"""
import psycopg2


def crear_cliente(db, usuario_id: int, datos: dict) -> dict:
    cur = db.cursor()
    try:
        cur.execute(
            """INSERT INTO clientes (nombre, tipo_documento, numero_documento, telefono,
                                     email, direccion, notas, creado_por)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
            (datos["nombre"], datos["tipo_documento"], datos["numero_documento"],
             datos["telefono"], datos["email"], datos["direccion"], datos["notas"], usuario_id),
        )
    except psycopg2.errors.UniqueViolation:
        db.rollback()
        raise ValueError(
            f"Ya existe un cliente con {datos['tipo_documento']} {datos['numero_documento']}."
        )
    cliente_id = cur.fetchone()["id"]
    db.commit()
    return {"id": cliente_id}
