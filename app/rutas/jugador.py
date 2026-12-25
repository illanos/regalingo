"""Páginas del jugador en el móvil: /r/<codigo>.

El jugador se identifica con una cookie que recibe al unirse. La cookie es
distinta para cada regalingo, así que se puede jugar a varios desde el mismo móvil.
"""

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app.fotos import ErrorFoto
from app.inscripcion import (
    borrar_regalo,
    guardar_regalo_jugador,
    jugador_por_token,
    regalo_anadido_por,
    unir_jugador_movil,
)
from app.modelos import Jugador, Regalingo, Regalo
from app.partida import ErrorPartida, contar, jugadores
from app.web import AjustesApp, RegalingoPublico, Sesion, leer_fotos, plantillas

router = APIRouter(prefix="/r/{codigo}")

DURACION_COOKIE = 7 * 24 * 3600  # una semana


def nombre_cookie(regalingo: Regalingo) -> str:
    return f"rg_{regalingo.codigo}"


def jugador_actual(request: Request, sesion, regalingo: Regalingo) -> Jugador | None:
    return jugador_por_token(sesion, regalingo, request.cookies.get(nombre_cookie(regalingo)))


def _pagina(request: Request, sesion, regalingo: Regalingo, error: str | None = None, nombre: str = ""):
    jugador = jugador_actual(request, sesion, regalingo)
    contexto = {
        "regalingo": regalingo,
        "jugador": jugador,
        "error": error,
        "nombre": nombre,
        "n_jugadores": contar(sesion, Jugador, regalingo),
        "n_regalos": contar(sesion, Regalo, regalingo),
    }
    if jugador is None:
        plantilla = "jugador/unirse.html"
    else:
        plantilla = "jugador/inicio.html"
        contexto["mi_regalo"] = regalo_anadido_por(sesion, jugador)
        contexto["jugadores"] = jugadores(sesion, regalingo)
    return plantillas.TemplateResponse(
        request, plantilla, contexto, status_code=400 if error else 200
    )


def _volver(regalingo: Regalingo) -> RedirectResponse:
    return RedirectResponse(f"/r/{regalingo.codigo}", status_code=303)


@router.get("", response_class=HTMLResponse)
def inicio(request: Request, sesion: Sesion, regalingo: RegalingoPublico):
    return _pagina(request, sesion, regalingo)


@router.post("/unirse")
def unirse(
    request: Request, sesion: Sesion, regalingo: RegalingoPublico, nombre: Annotated[str, Form()] = ""
):
    if jugador_actual(request, sesion, regalingo):
        return _volver(regalingo)
    try:
        jugador = unir_jugador_movil(sesion, regalingo, nombre)
    except ErrorPartida as e:
        return _pagina(request, sesion, regalingo, error=str(e), nombre=nombre)
    respuesta = _volver(regalingo)
    respuesta.set_cookie(
        nombre_cookie(regalingo),
        jugador.token,
        max_age=DURACION_COOKIE,
        httponly=True,
        samesite="lax",
    )
    return respuesta


@router.post("/mi-regalo")
def guardar_mi_regalo(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoPublico,
    foto: Annotated[UploadFile | str | None, File()] = None,
):
    jugador = jugador_actual(request, sesion, regalingo)
    if jugador is None:
        return _volver(regalingo)
    try:
        fotos = leer_fotos([foto] if foto else [], ajustes.tamano_max_foto_mb)
        guardar_regalo_jugador(
            sesion,
            regalingo,
            jugador,
            fotos[0] if fotos else None,
            ajustes.carpeta_fotos,
            ajustes.tamano_max_foto_mb,
        )
    except (ErrorPartida, ErrorFoto) as e:
        return _pagina(request, sesion, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/mi-regalo/borrar")
def borrar_mi_regalo(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoPublico):
    jugador = jugador_actual(request, sesion, regalingo)
    regalo = regalo_anadido_por(sesion, jugador) if jugador else None
    if regalo is None:
        return _volver(regalingo)
    try:
        borrar_regalo(sesion, regalingo, regalo.id, ajustes.carpeta_fotos)
    except ErrorPartida as e:
        return _pagina(request, sesion, regalingo, error=str(e))
    return _volver(regalingo)
