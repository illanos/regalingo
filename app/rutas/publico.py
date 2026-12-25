"""Páginas públicas de un regalingo: la pantalla de juego, el QR y la página para unirse."""

import io

import qrcode
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from app.modelos import Jugador, Regalo
from app.partida import contar
from app.web import AjustesApp, RegalingoPublico, Sesion, plantillas, url_jugadores

router = APIRouter()


@router.get("/pantalla/{codigo}", response_class=HTMLResponse)
def pantalla(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoPublico):
    """Pantalla de juego para la tele o el proyector: sin controles, se actualiza sola."""
    return plantillas.TemplateResponse(
        request,
        "pantalla.html",
        {
            "regalingo": regalingo,
            "n_jugadores": contar(sesion, Jugador, regalingo),
            "n_regalos": contar(sesion, Regalo, regalingo),
            "url_jugadores": url_jugadores(ajustes, regalingo),
        },
    )


@router.get("/r/{codigo}/qr.png")
def qr(ajustes: AjustesApp, regalingo: RegalingoPublico):
    imagen = qrcode.make(url_jugadores(ajustes, regalingo), box_size=10, border=2)
    datos = io.BytesIO()
    imagen.save(datos, format="PNG")
    return Response(datos.getvalue(), media_type="image/png")


@router.get("/r/{codigo}", response_class=HTMLResponse)
def unirse(request: Request, regalingo: RegalingoPublico):
    # La página para unirse (nombre, cookie, subir el regalo) llega en la Fase 3.
    return plantillas.TemplateResponse(request, "unirse.html", {"regalingo": regalingo})
