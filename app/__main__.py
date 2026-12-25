"""Arranca el servidor: ``uv run python -m app`` (o ``./arrancar.sh``)."""

import argparse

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
    if not ajustes.url_publica and detectar_ip_local() is None:
        lineas.append("  ! No se ha detectado ninguna red: conecta el portátil a la Wi-Fi.")
    lineas += [
        f"  Si los móviles no conectan, revisa que el cortafuegos permita el puerto {ajustes.puerto}",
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
