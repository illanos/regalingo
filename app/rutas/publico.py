"""Páginas públicas de un regalingo: la pantalla de juego y el QR para unirse."""

import io

import qrcode
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, Response

from app.modelos import Estado, Jugador, Regalo
from app.partida import contar, jugadores, regalos, votos_que_faltan
from app.resumen import orden_del_pase, resumen_jugador
from app.revelacion import contexto_resultados
from app.web import AjustesApp, RegalingoPublico, Sesion, plantillas, url_jugadores

router = APIRouter()


@router.get("/pantalla/{codigo}", response_class=HTMLResponse)
def pantalla(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoPublico):
    """Pantalla de juego para la tele o el proyector: sin controles, se actualiza sola."""
    ficha, ficha_n = None, 0
    if regalingo.estado == Estado.FINALIZADO and regalingo.resumen_en_pantalla is not None:
        jugador = sesion.get(Jugador, regalingo.resumen_en_pantalla)
        if jugador is not None:
            ficha = resumen_jugador(sesion, regalingo, jugador)
            orden = orden_del_pase(sesion, regalingo)
            ficha_n = orden.index(jugador.id) + 1 if jugador.id in orden else 0
    return plantillas.TemplateResponse(
        request,
        "pantalla.html",
        {
            **contexto_resultados(sesion, regalingo),
            "regalingo": regalingo,
            "jugadores": jugadores(sesion, regalingo),
            "regalos": regalos(sesion, regalingo),
            "terminados": {j for j, n in votos_que_faltan(sesion, regalingo).items() if n == 0}
            if regalingo.estado == Estado.VOTACION
            else set(),
            "n_jugadores": contar(sesion, Jugador, regalingo),
            "n_regalos": contar(sesion, Regalo, regalingo),
            "url_jugadores": url_jugadores(ajustes, regalingo),
            "ficha": ficha,
            "ficha_n": ficha_n,
        },
    )


@router.get("/r/{codigo}/qr.png")
def qr(ajustes: AjustesApp, regalingo: RegalingoPublico):
    imagen = qrcode.make(url_jugadores(ajustes, regalingo), box_size=10, border=2)
    datos = io.BytesIO()
    imagen.save(datos, format="PNG")
    return Response(datos.getvalue(), media_type="image/png")
