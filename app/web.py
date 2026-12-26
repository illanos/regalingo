"""Piezas comunes de las páginas web: plantillas y dependencias de FastAPI."""

import io
from pathlib import Path
from typing import Annotated

import qrcode
from fastapi import Depends, HTTPException, Request, Response, UploadFile
from fastapi.templating import Jinja2Templates
from starlette.datastructures import UploadFile as ArchivoSubido
from sqlmodel import Session, select

from app.animales import animal_del_puesto
from app.bd import obtener_sesion
from app.config import Ajustes
from app.fotos import ErrorFoto
from app.modelos import Jugador, Regalingo
from app.partida import NOMBRES_ESTADO, buscar_por_codigo
from app.red import detectar_ip_local, url_publica

plantillas = Jinja2Templates(directory=Path(__file__).resolve().parent / "templates")
plantillas.env.globals["NOMBRES_ESTADO"] = NOMBRES_ESTADO
plantillas.env.globals["animal_del_puesto"] = animal_del_puesto


def cuantos(n: int, singular: str, plural: str | None = None) -> str:
    """«1 punto», «2 puntos», «1 jugador», «3 jugadores». En plantillas: {{ n|cuantos("punto") }}."""
    if plural is None:
        plural = singular + ("s" if singular[-1] in "aeiouáéó" else "es")
    return f"{n} {singular if n == 1 else plural}"


plantillas.env.filters["cuantos"] = cuantos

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


def url_recuperacion(ajustes: Ajustes, regalingo: Regalingo, jugador: Jugador) -> str:
    """Enlace de un solo uso para que un jugador recupere su acceso (ver inscripcion.recuperar_acceso)."""
    return f"{url_jugadores(ajustes, regalingo)}/entrar/{jugador.token_recuperacion}"


def png_qr(texto: str) -> Response:
    imagen = qrcode.make(texto, box_size=10, border=2)
    datos = io.BytesIO()
    imagen.save(datos, format="PNG")
    return Response(datos.getvalue(), media_type="image/png", headers={"Cache-Control": "no-store"})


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


def leer_fotos(archivos: list[UploadFile | str] | None, tamano_max_mb: int) -> list[bytes]:
    """Lee las fotos de un formulario, sin cargar en memoria más de lo permitido.

    Ignora los campos de archivo vacíos: si no se elige nada, el navegador manda
    el campo igualmente y llega como texto vacío o como archivo sin nombre.
    """
    limite = tamano_max_mb * 1024 * 1024
    fotos = []
    for archivo in archivos or []:
        if not isinstance(archivo, ArchivoSubido) or not archivo.filename:
            continue
        datos = archivo.file.read(limite + 1)
        if len(datos) > limite:
            raise ErrorFoto(f"La foto «{archivo.filename}» es demasiado grande (máximo {tamano_max_mb} MB).")
        if datos:
            fotos.append(datos)
    return fotos
