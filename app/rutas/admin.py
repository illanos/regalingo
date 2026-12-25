"""Panel del administrador: /admin/<admin_token>."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.modelos import Estado, Regalingo
from app.partida import (
    ErrorPartida,
    actualizar_ajustes,
    avanzar,
    jugadores,
    paso_siguiente,
    regalos,
)
from app.web import AjustesApp, RegalingoAdmin, Sesion, plantillas, url_jugadores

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
    return RedirectResponse(f"/admin/{regalingo.admin_token}", status_code=303)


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
    return RedirectResponse(f"/admin/{regalingo.admin_token}", status_code=303)
