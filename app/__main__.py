"""Arranca el servidor: ``uv run python -m app`` (o ``./arrancar.sh``)."""

import argparse
import sys

import uvicorn

from app.config import obtener_ajustes
from app.red import detectar_ip_local, url_publica


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor de Regalingo")
    parser.add_argument(
        "--recarga",
        action="store_true",
        help="reinicia el servidor al cambiar el código (para desarrollo)",
    )
    args = parser.parse_args()

    ajustes = obtener_ajustes()
    lineas = [
        "",
        "  Regalingo en marcha",
        f"  · En este portátil:          http://localhost:{ajustes.puerto}",
        f"  · Móviles (misma Wi-Fi):     {url_publica(ajustes)}",
    ]
    ip = detectar_ip_local()
    if not ajustes.url_publica and ip is None:
        lineas.append("  ! No se ha detectado ninguna red: conecta el portátil a la Wi-Fi.")
    if ip and not ajustes.url_publica and sys.platform.startswith("linux"):
        red = ".".join(ip.split(".")[:3]) + ".0/24"
        lineas += [
            "  Si los móviles no conectan, abre el puerto en el cortafuegos:",
            f"    sudo ufw allow from {red} to any port {ajustes.puerto} proto tcp",
        ]
    elif ip and not ajustes.url_publica:
        lineas.append("  Si los móviles no conectan, permite a Python en el cortafuegos (ver el README).")
    lineas += [
        "  Para pararlo: Ctrl+C",
        "",
    ]
    print("\n".join(lineas), flush=True)

    uvicorn.run(
        "app.main:app",
        host=ajustes.host,
        port=ajustes.puerto,
        reload=args.recarga,
        proxy_headers=True,
    )


if __name__ == "__main__":
    main()
