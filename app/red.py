"""Utilidades de red: averiguar a qué dirección se tienen que conectar los móviles."""

import socket

from app.config import Ajustes


def detectar_ip_local() -> str | None:
    """Devuelve la IP del portátil en la red local (p. ej. 192.168.1.150), o None.

    Abre un socket UDP hacia una dirección privada para que el sistema elija la
    interfaz de red de salida. No se envía ningún paquete y no hace falta internet,
    solo estar conectado a una red.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.254.254.254", 1))
            ip = s.getsockname()[0]
        except OSError:
            return None
    return None if ip.startswith("127.") else ip


def url_publica(ajustes: Ajustes) -> str:
    """Dirección base a la que se conectan los jugadores, sin barra final."""
    if ajustes.url_publica:
        return ajustes.url_publica.rstrip("/")
    ip = detectar_ip_local() or "127.0.0.1"
    return f"http://{ip}:{ajustes.puerto}"
