"""Páginas del jugador en el móvil: /r/<codigo>.

El jugador se identifica con una cookie que recibe al unirse. La cookie es
distinta para cada regalingo, así que se puede jugar a varios desde el mismo móvil.
"""

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app.fotos import ErrorFoto
from app.inscripcion import (
    borrar_regalo,
    guardar_regalo_jugador,
    jugador_por_recuperacion,
    jugador_por_token,
    recuperar_acceso,
    regalo_anadido_por,
    unir_jugador_movil,
)
from app.modelos import Estado, Jugador, Regalingo, Regalo
from app.partida import ErrorPartida, contar, jugadores
from app.resumen import resumen_jugador
from app.revelacion import contexto_resultados
from app.votacion import (
    ES_MIO,
    puede_decir_es_mio,
    regalo_por_numero,
    regalos_a_votar,
    siguiente_pendiente,
    votar,
    votos_de,
)
from app.web import AjustesApp, RegalingoPublico, Sesion, leer_fotos, plantillas

router = APIRouter(prefix="/r/{codigo}")

DURACION_COOKIE = 7 * 24 * 3600  # una semana


def nombre_cookie(regalingo: Regalingo) -> str:
    return f"rg_{regalingo.codigo}"


def jugador_actual(request: Request, sesion, regalingo: Regalingo) -> Jugador | None:
    return jugador_por_token(sesion, regalingo, request.cookies.get(nombre_cookie(regalingo)))


def _dar_cookie(respuesta: RedirectResponse, regalingo: Regalingo, jugador: Jugador) -> RedirectResponse:
    respuesta.set_cookie(
        nombre_cookie(regalingo), jugador.token, max_age=DURACION_COOKIE, httponly=True, samesite="lax"
    )
    return respuesta


def _contexto_votacion(sesion, regalingo: Regalingo, jugador: Jugador) -> dict:
    a_votar = regalos_a_votar(sesion, regalingo, jugador)
    votos = votos_de(sesion, jugador)
    return {
        "a_votar": a_votar,
        "votos": votos,
        "nombres": {j.id: j.nombre for j in jugadores(sesion, regalingo)},
        "n_votados": sum(1 for g in a_votar if g.id in votos),
        "pendiente": siguiente_pendiente(sesion, regalingo, jugador),
    }


def _mi_voto(sesion, jugador: Jugador, regalo: Regalo | None):
    """Lo que votó el jugador para el regalo que se está revelando."""
    if regalo is None:
        return None
    return votos_de(sesion, jugador).get(regalo.id)


def _pagina(request: Request, sesion, regalingo: Regalingo, error: str | None = None, nombre: str = ""):
    jugador = jugador_actual(request, sesion, regalingo)
    contexto = {
        "regalingo": regalingo,
        "jugador": jugador,
        "error": error,
        "aviso": request.query_params.get("aviso"),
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
        if regalingo.estado == Estado.VOTACION:
            contexto.update(_contexto_votacion(sesion, regalingo, jugador))
        elif regalingo.estado != Estado.INSCRIPCION:
            contexto.update(contexto_resultados(sesion, regalingo))
            contexto["mi_voto"] = _mi_voto(sesion, jugador, contexto.get("revelando"))
            podio = contexto.get("podio")
            if podio is not None:
                contexto["mi_fila"] = next(f for f in podio.filas if f.jugador_id == jugador.id)
    return plantillas.TemplateResponse(
        request, plantilla, contexto, status_code=400 if error else 200
    )


def _volver(regalingo: Regalingo, ruta: str = "", aviso: str | None = None) -> RedirectResponse:
    url = f"/r/{regalingo.codigo}{ruta}"
    if aviso:
        url += f"?aviso={quote(aviso)}"
    return RedirectResponse(url, status_code=303)


@router.get("", response_class=HTMLResponse)
def inicio(request: Request, sesion: Sesion, regalingo: RegalingoPublico):
    return _pagina(request, sesion, regalingo)


@router.get("/resumen", response_class=HTMLResponse)
def ver_resumen(request: Request, sesion: Sesion, regalingo: RegalingoPublico):
    """Resumen final del jugador, con tarjetas animadas. Solo al terminar la partida."""
    jugador = jugador_actual(request, sesion, regalingo)
    if jugador is None or regalingo.estado != Estado.FINALIZADO:
        return _volver(regalingo)
    return plantillas.TemplateResponse(
        request,
        "resumen.html",
        {
            "regalingo": regalingo,
            "resumen": resumen_jugador(sesion, regalingo, jugador),
            "volver": f"/r/{regalingo.codigo}",
            "tu": True,
        },
    )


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
    return _dar_cookie(_volver(regalingo), regalingo, jugador)


# --- Recuperar el acceso desde otro navegador ---


@router.get("/entrar/{token}", response_class=HTMLResponse)
def ver_entrar(request: Request, sesion: Sesion, regalingo: RegalingoPublico, token: str):
    """Página del enlace de recuperación. Pide confirmar con un botón: así las vistas
    previas de enlaces (WhatsApp, Telegram…) no gastan el enlace al abrirlo."""
    jugador = jugador_por_recuperacion(sesion, regalingo, token)
    return plantillas.TemplateResponse(
        request,
        "jugador/entrar.html",
        {"regalingo": regalingo, "jugador": jugador, "actual": jugador_actual(request, sesion, regalingo)},
        status_code=200 if jugador else 404,
    )


@router.post("/entrar/{token}")
def entrar(sesion: Sesion, regalingo: RegalingoPublico, token: str):
    try:
        jugador = recuperar_acceso(sesion, regalingo, token)
    except ErrorPartida as e:
        return _volver(regalingo, aviso=str(e))
    respuesta = _volver(regalingo, aviso=f"¡Hola, {jugador.nombre}! Ya puedes seguir jugando desde aquí.")
    return _dar_cookie(respuesta, regalingo, jugador)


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


# --- Votación ---


@router.get("/regalo/{numero}", response_class=HTMLResponse)
def ver_regalo(request: Request, sesion: Sesion, regalingo: RegalingoPublico, numero: int):
    jugador = jugador_actual(request, sesion, regalingo)
    if jugador is None or regalingo.estado != Estado.VOTACION:
        return _volver(regalingo)
    contexto = _contexto_votacion(sesion, regalingo, jugador)
    a_votar = contexto["a_votar"]
    indice = next((i for i, g in enumerate(a_votar) if g.numero == numero), None)
    if indice is None:
        return _volver(regalingo)
    regalo = a_votar[indice]
    votos = contexto["votos"]
    # En qué regalo está ya cada nombre, para avisar de que elegirlo lo mueve.
    usado_en = {
        (v.votado_id or ES_MIO): g.numero for g in a_votar if (v := votos.get(g.id)) and g.id != regalo.id
    }
    otros = sorted(
        (j for j in jugadores(sesion, regalingo) if j.id != jugador.id), key=lambda j: j.nombre.lower()
    )
    contexto.update(
        {
            "regalingo": regalingo,
            "jugador": jugador,
            "regalo": regalo,
            "voto": votos.get(regalo.id),
            "anterior": a_votar[indice - 1] if indice > 0 else None,
            "siguiente": a_votar[indice + 1] if indice + 1 < len(a_votar) else None,
            "otros": otros,
            "usado_en": usado_en,
            "puede_es_mio": puede_decir_es_mio(sesion, jugador),
            "ES_MIO": ES_MIO,
            "aviso": request.query_params.get("aviso"),
        }
    )
    return plantillas.TemplateResponse(request, "jugador/regalo.html", contexto)


@router.post("/regalo/{numero}")
def votar_regalo(
    request: Request,
    sesion: Sesion,
    regalingo: RegalingoPublico,
    numero: int,
    eleccion: Annotated[str, Form()] = "",
):
    jugador = jugador_actual(request, sesion, regalingo)
    if jugador is None:
        return _volver(regalingo)
    try:
        regalo = regalo_por_numero(sesion, regalingo, numero)
        pendientes = votar(sesion, regalingo, jugador, regalo, eleccion)
    except ErrorPartida as e:
        return _volver(regalingo, aviso=str(e))
    aviso = None
    if pendientes:
        quien = "«Es el mío»" if eleccion == ES_MIO else _nombre_votado(sesion, eleccion)
        aviso = f"Has movido {quien} del regalo {pendientes[0].numero}, que queda sin votar."
    siguiente = siguiente_pendiente(sesion, regalingo, jugador, despues_de=numero)
    if siguiente is None:
        return _volver(regalingo, aviso=aviso or "¡Has votado todos los regalos! Puedes cambiar tus votos hasta que se cierre la votación.")
    return _volver(regalingo, f"/regalo/{siguiente.numero}", aviso)


def _nombre_votado(sesion, eleccion: str) -> str:
    jugador = sesion.get(Jugador, int(eleccion))
    return f"a {jugador.nombre}" if jugador else "ese nombre"
