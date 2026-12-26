"""Página de inicio: en el portátil, crear y listar regalingos; en el móvil, unirse con un código."""

from typing import Annotated

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlmodel import select

from app.modelos import Jugador, Regalingo
from app.partida import ErrorPartida, buscar_por_codigo, contar, crear_regalingo
from app.red import detectar_ip_local, url_publica
from app.web import AjustesApp, Sesion, es_local, plantillas

router = APIRouter()


def _pagina_inicio(request: Request, sesion, ajustes, error: str | None = None, codigo: str = ""):
    local = es_local(request, ajustes)
    lista = []
    if local:
        for r in sesion.exec(select(Regalingo).order_by(Regalingo.creado_en.desc())):
            lista.append((r, contar(sesion, Jugador, r)))
    return plantillas.TemplateResponse(
        request,
        "inicio.html",
        {
            "local": local,
            "regalingos": lista,
            "url_publica": url_publica(ajustes),
            "sin_red": not ajustes.url_publica and detectar_ip_local() is None,
            "error": error,
            "codigo": codigo,
        },
        status_code=400 if error else 200,
    )


@router.get("/", response_class=HTMLResponse)
def inicio(request: Request, sesion: Sesion, ajustes: AjustesApp):
    return _pagina_inicio(request, sesion, ajustes)


@router.post("/regalingos")
def nuevo_regalingo(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    nombre: Annotated[str, Form()] = "",
    n_premios: Annotated[int, Form()] = 0,
):
    if not es_local(request, ajustes):
        return _pagina_inicio(request, sesion, ajustes, error="Solo se pueden crear regalingos desde el portátil.")
    try:
        regalingo = crear_regalingo(sesion, nombre, n_premios)
    except ErrorPartida as e:
        return _pagina_inicio(request, sesion, ajustes, error=str(e))
    return RedirectResponse(f"/admin/{regalingo.admin_token}", status_code=303)


@router.get("/unirse")
def unirse_con_codigo(request: Request, sesion: Sesion, ajustes: AjustesApp, codigo: str = ""):
    regalingo = buscar_por_codigo(sesion, codigo)
    if regalingo is None:
        return _pagina_inicio(
            request, sesion, ajustes, error="No hay ningún regalingo con ese código.", codigo=codigo
        )
    return RedirectResponse(f"/r/{regalingo.codigo}", status_code=303)
