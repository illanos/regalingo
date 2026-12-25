"""Piezas comunes de las páginas web: plantillas y dependencias de FastAPI."""

from pathlib import Path
from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.bd import obtener_sesion
from app.config import Ajustes
from app.modelos import Regalingo
from app.partida import NOMBRES_ESTADO, buscar_por_codigo
from app.red import detectar_ip_local, url_publica

plantillas = Jinja2Templates(directory=Path(__file__).resolve().parent / "templates")
plantillas.env.globals["NOMBRES_ESTADO"] = NOMBRES_ESTADO

Sesion = Annotated[Session, Depends(obtener_sesion)]


def obtener_ajustes_app(request: Request) -> Ajustes:
    return request.app.state.ajustes


AjustesApp = Annotated[Ajustes, Depends(obtener_ajustes_app)]


def es_local(request: Request, ajustes: Ajustes) -> bool:
    """¿La petición viene del propio portátil?

    Crear regalingos y ver la lista de los guardados solo se permite desde el
    portátil, salvo que se desactive con REGALINGO_ADMIN_SOLO_LOCAL=false
    (necesario en Docker o en un servidor web).
    """
    if not ajustes.admin_solo_local:
        return True
    cliente = request.client.host if request.client else ""
    return cliente in {"127.0.0.1", "::1"} or cliente == detectar_ip_local()


def url_jugadores(ajustes: Ajustes, regalingo: Regalingo) -> str:
    """Dirección para unirse a un regalingo: la que lleva el QR."""
    return f"{url_publica(ajustes)}/r/{regalingo.codigo}"


def regalingo_por_token(admin_token: str, sesion: Sesion) -> Regalingo:
    regalingo = sesion.exec(select(Regalingo).where(Regalingo.admin_token == admin_token)).first()
    if regalingo is None:
        raise HTTPException(404, "Este enlace de administración no existe.")
    return regalingo


def regalingo_por_codigo(codigo: str, sesion: Sesion) -> Regalingo:
    regalingo = buscar_por_codigo(sesion, codigo)
    if regalingo is None:
        raise HTTPException(404, "No hay ningún regalingo con ese código.")
    return regalingo


RegalingoAdmin = Annotated[Regalingo, Depends(regalingo_por_token)]
RegalingoPublico = Annotated[Regalingo, Depends(regalingo_por_codigo)]
