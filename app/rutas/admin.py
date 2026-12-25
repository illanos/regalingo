"""Panel del administrador: /admin/<admin_token>."""

from typing import Annotated

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app.fotos import ErrorFoto
from app.inscripcion import (
    alta_jugador_papel,
    anadir_regalos_admin,
    borrar_jugador,
    borrar_regalo,
    renombrar_jugador,
)
from app.modelos import Estado, Regalingo
from app.partida import (
    ErrorPartida,
    actualizar_ajustes,
    avanzar,
    jugadores,
    paso_siguiente,
    regalos,
)
from app.web import AjustesApp, RegalingoAdmin, Sesion, leer_fotos, plantillas, url_jugadores

router = APIRouter(prefix="/admin/{admin_token}")


def _panel(request: Request, sesion, ajustes, regalingo: Regalingo, error: str | None = None):
    return plantillas.TemplateResponse(
        request,
        "admin/panel.html",
        {
            "regalingo": regalingo,
            "estados": list(Estado),
            "jugadores": jugadores(sesion, regalingo),
            "regalos": regalos(sesion, regalingo),
            "paso": paso_siguiente(sesion, regalingo),
            "url_jugadores": url_jugadores(ajustes, regalingo),
            "error": error,
        },
        status_code=400 if error else 200,
    )


def _volver(regalingo: Regalingo) -> RedirectResponse:
    return RedirectResponse(f"/admin/{regalingo.admin_token}", status_code=303)


@router.get("", response_class=HTMLResponse)
def panel(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin):
    return _panel(request, sesion, ajustes, regalingo)


@router.post("/avanzar")
def avanzar_fase(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    forzar: Annotated[bool, Form()] = False,
):
    try:
        avanzar(sesion, regalingo, forzar=forzar)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/ajustes")
def guardar_ajustes(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    nombre: Annotated[str, Form()],
    top_n: Annotated[int, Form()],
    puntos_acierto: Annotated[int, Form()],
    puntos_dueno_max: Annotated[int, Form()],
):
    try:
        actualizar_ajustes(sesion, regalingo, nombre, top_n, puntos_acierto, puntos_dueno_max)
    except ErrorPartida as e:
        sesion.refresh(regalingo)
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


# --- Jugadores ---


@router.post("/jugadores")
def nuevo_jugador_papel(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    nombre: Annotated[str, Form()] = "",
):
    try:
        alta_jugador_papel(sesion, regalingo, nombre)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/jugadores/{jugador_id}/renombrar")
def renombrar(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    jugador_id: int,
    nombre: Annotated[str, Form()] = "",
):
    try:
        renombrar_jugador(sesion, regalingo, jugador_id, nombre)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/jugadores/{jugador_id}/borrar")
def borrar(
    request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin, jugador_id: int
):
    try:
        borrar_jugador(sesion, regalingo, jugador_id, ajustes.carpeta_fotos)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


# --- Regalos ---


@router.post("/regalos")
def nuevos_regalos(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    fotos: Annotated[list[UploadFile | str] | None, File()] = None,
    sin_foto: Annotated[int, Form()] = 0,
):
    try:
        datos = leer_fotos(fotos, ajustes.tamano_max_foto_mb)
        anadir_regalos_admin(
            sesion, regalingo, datos, sin_foto, ajustes.carpeta_fotos, ajustes.tamano_max_foto_mb
        )
    except (ErrorPartida, ErrorFoto) as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/regalos/{regalo_id}/borrar")
def quitar_regalo(
    request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin, regalo_id: int
):
    try:
        borrar_regalo(sesion, regalingo, regalo_id, ajustes.carpeta_fotos)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)
