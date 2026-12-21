"""Regla de caja cerrada (RF-09, caja diaria).

Responsabilidad: impedir movimientos de EFECTIVO en un día cuya caja ya fue
cerrada (el arqueo quedaría descuadrado). Lo usan, dentro de su transacción,
los ingresos/egresos manuales y los pagos a proveedores.

Está separado de finanzas_caja_diaria para evitar una importación circular
(la caja diaria lee los flujos de ingresos/egresos, y éstos usan esta regla).

Concurrencia: toma un bloqueo compartido (FOR SHARE) sobre la caja del día;
cerrar la caja requiere FOR UPDATE, así que un cierre y un movimiento
simultáneos se serializan.
"""


def verificar_caja_no_cerrada(cur, fecha) -> None:
    cur.execute("SELECT estado FROM cajas_diarias WHERE fecha = %s FOR SHARE", (fecha,))
    caja = cur.fetchone()
    if caja and caja["estado"] == "cerrada":
        raise ValueError(f"La caja del {fecha.isoformat()} ya está cerrada: no se pueden "
                         "registrar ni anular movimientos en efectivo de ese día.")
