"""Panel del administrador: /admin/<admin_token>."""

from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse

from app.fotos import ErrorFoto
from app.inscripcion import (
    alta_jugador_papel,
    obtener_jugador,
    anadir_regalos_admin,
    borrar_jugador,
    borrar_regalo,
    crear_enlace_recuperacion,
    renombrar_jugador,
)
from app.modelos import Estado, Regalingo, TipoJugador
from app.partida import (
    ErrorPartida,
    actualizar_ajustes,
    avanzar,
    jugadores,
    paso_siguiente,
    regalos,
)
from app.revelacion import (
    candidatos_dueno,
    contexto_resultados,
    dueno_propuesto,
    mostrar_regalo,
    mostrar_siguiente_puesto,
    revelar,
    siguiente_sin_revelar,
)
from app.votacion import (
    ES_MIO,
    estado_votos,
    puede_decir_es_mio,
    regalos_a_votar,
    rellenar_votos,
    votos_de,
)
from app.resumen import poner_en_pantalla, resumen_jugador, siguiente_en_pantalla
from app.tombola import deshacer_sacado, empezar_tombola, marcar_sacado
from app.trofeos import entregar_siguiente_trofeo
from app.web import (
    AjustesApp,
    RegalingoAdmin,
    Sesion,
    leer_fotos,
    plantillas,
    png_qr,
    url_jugadores,
    url_recuperacion,
)

router = APIRouter(prefix="/admin/{admin_token}")


def _contexto_revelacion(sesion, regalingo: Regalingo) -> dict:
    if regalingo.estado not in (Estado.REVELACION, Estado.PREMIOS, Estado.FINALIZADO):
        return {}
    contexto = contexto_resultados(sesion, regalingo)
    revelando = contexto.get("revelando")
    if revelando is not None:
        propuesto, motivo = dueno_propuesto(sesion, regalingo, revelando)
        contexto.update(
            propuesto=propuesto,
            motivo=motivo,
            candidatos=candidatos_dueno(sesion, regalingo, revelando),
        )
    if regalingo.estado == Estado.REVELACION:
        contexto["siguiente_regalo"] = siguiente_sin_revelar(sesion, regalingo)
    return contexto


def _panel(request: Request, sesion, ajustes, regalingo: Regalingo, error: str | None = None):
    return plantillas.TemplateResponse(
        request,
        "admin/panel.html",
        {
            **_contexto_revelacion(sesion, regalingo),
            "regalingo": regalingo,
            "estados": list(Estado),
            "jugadores": jugadores(sesion, regalingo),
            "regalos": regalos(sesion, regalingo),
            "paso": paso_siguiente(sesion, regalingo),
            "estado_votos": estado_votos(sesion, regalingo)
            if regalingo.estado == Estado.VOTACION
            else [],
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
    n_premios: Annotated[int | None, Form()] = None,
    porcentaje_podio: Annotated[int | None, Form()] = None,
):
    try:
        actualizar_ajustes(
            sesion, regalingo, nombre, top_n, puntos_acierto, puntos_dueno_max, n_premios, porcentaje_podio
        )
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


# --- Recuperar el acceso de un jugador ---


@router.post("/acceso")
def nuevo_acceso(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    jugador_id: Annotated[int, Form()],
):
    try:
        crear_enlace_recuperacion(sesion, regalingo, jugador_id)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return RedirectResponse(f"/admin/{regalingo.admin_token}/acceso/{jugador_id}", status_code=303)


@router.get("/acceso/{jugador_id}", response_class=HTMLResponse)
def ver_acceso(
    request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin, jugador_id: int
):
    """QR personal para que el jugador lo escanee con su móvil nuevo. Se actualiza solo
    y avisa cuando el jugador ya ha entrado."""
    try:
        jugador = obtener_jugador(sesion, regalingo, jugador_id)
    except ErrorPartida:
        return _volver(regalingo)
    if jugador.tipo != TipoJugador.MOVIL:
        return _volver(regalingo)
    return plantillas.TemplateResponse(
        request,
        "admin/acceso.html",
        {
            "regalingo": regalingo,
            "jugador": jugador,
            "url": url_recuperacion(ajustes, regalingo, jugador) if jugador.token_recuperacion else None,
        },
    )


@router.get("/acceso/{jugador_id}/qr.png")
def qr_acceso(sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin, jugador_id: int):
    try:
        jugador = obtener_jugador(sesion, regalingo, jugador_id)
    except ErrorPartida:
        raise HTTPException(404) from None
    if not jugador.token_recuperacion:
        raise HTTPException(404)
    return png_qr(url_recuperacion(ajustes, regalingo, jugador))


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


# --- Votos en papel y votos que faltan ---


def _formulario_votos(
    request: Request, sesion, regalingo: Regalingo, jugador_id: int, error=None, elecciones=None
):
    jugador = obtener_jugador(sesion, regalingo, jugador_id)
    votos = votos_de(sesion, jugador)
    en_papel = jugador.tipo == TipoJugador.PAPEL
    a_votar = regalos_a_votar(sesion, regalingo, jugador)
    if not en_papel:
        # De los jugadores con móvil solo se ven los regalos que les faltan
        # y los nombres que no han usado: sus votos son secretos.
        a_votar = [g for g in a_votar if g.id not in votos]
    usados = {v.votado_id or ES_MIO for v in votos.values()} if not en_papel else set()
    otros = sorted(
        (j for j in jugadores(sesion, regalingo) if j.id != jugador.id and j.id not in usados),
        key=lambda j: j.nombre.lower(),
    )
    return plantillas.TemplateResponse(
        request,
        "admin/votos.html",
        {
            "regalingo": regalingo,
            "jugador": jugador,
            "en_papel": en_papel,
            "a_votar": a_votar,
            # Lo que sale elegido en cada regalo: lo enviado si hubo un error, o los votos en papel.
            "elegido": {k: str(v) for k, v in elecciones.items()}
            if elecciones is not None
            else {g: str(v.votado_id or ES_MIO) for g, v in votos.items()} if en_papel else {},
            "otros": otros,
            "puede_es_mio": ES_MIO not in usados and puede_decir_es_mio(sesion, jugador),
            "ES_MIO": ES_MIO,
            "error": error,
        },
        status_code=400 if error else 200,
    )


@router.get("/resumenes", response_class=HTMLResponse)
def ver_resumenes(request: Request, sesion: Sesion, regalingo: RegalingoAdmin, error: str | None = None):
    """Todos los resúmenes, con el pase por la pantalla de juego."""
    if regalingo.estado != Estado.FINALIZADO:
        return _volver(regalingo)
    resumenes = [resumen_jugador(sesion, regalingo, jugador) for jugador in jugadores(sesion, regalingo)]
    resumenes.sort(key=lambda r: (r.fila.puesto, r.jugador.nombre.lower()))
    return plantillas.TemplateResponse(
        request,
        "admin/resumenes.html",
        {"regalingo": regalingo, "resumenes": resumenes, "error": error},
        status_code=400 if error else 200,
    )


def _volver_a_resumenes(regalingo: Regalingo) -> RedirectResponse:
    return RedirectResponse(f"/admin/{regalingo.admin_token}/resumenes", status_code=303)


@router.post("/pantalla/resumen")
def resumen_en_pantalla(
    request: Request,
    sesion: Sesion,
    regalingo: RegalingoAdmin,
    jugador_id: Annotated[str, Form()] = "",
    volver: Annotated[str, Form()] = "resumenes",
):
    try:
        poner_en_pantalla(sesion, regalingo, int(jugador_id) if jugador_id.isdigit() else None)
    except ErrorPartida as e:
        return ver_resumenes(request, sesion, regalingo, error=str(e))
    return _volver(regalingo) if volver == "panel" else _volver_a_resumenes(regalingo)


@router.post("/pantalla/resumen/siguiente")
def siguiente_resumen(
    request: Request, sesion: Sesion, regalingo: RegalingoAdmin, volver: Annotated[str, Form()] = "resumenes"
):
    try:
        siguiente_en_pantalla(sesion, regalingo)
    except ErrorPartida as e:
        return ver_resumenes(request, sesion, regalingo, error=str(e))
    return _volver(regalingo) if volver == "panel" else _volver_a_resumenes(regalingo)


@router.get("/resumen/{jugador_id}", response_class=HTMLResponse)
def ver_resumen(request: Request, sesion: Sesion, regalingo: RegalingoAdmin, jugador_id: int):
    """Resumen final de un jugador, para enseñarlo en el portátil o en la tele (los de papel no tienen móvil)."""
    if regalingo.estado != Estado.FINALIZADO:
        return _volver(regalingo)
    try:
        jugador = obtener_jugador(sesion, regalingo, jugador_id)
    except ErrorPartida:
        return _volver(regalingo)
    return plantillas.TemplateResponse(
        request,
        "resumen.html",
        {
            "regalingo": regalingo,
            "resumen": resumen_jugador(sesion, regalingo, jugador),
            "volver": f"/admin/{regalingo.admin_token}",
            "tu": False,
        },
    )


@router.get("/votos/{jugador_id}", response_class=HTMLResponse)
def ver_votos(request: Request, sesion: Sesion, regalingo: RegalingoAdmin, jugador_id: int):
    try:
        return _formulario_votos(request, sesion, regalingo, jugador_id)
    except ErrorPartida:
        return _volver(regalingo)


@router.post("/votos/{jugador_id}")
async def guardar_votos(request: Request, sesion: Sesion, regalingo: RegalingoAdmin, jugador_id: int):
    formulario = await request.form()
    elecciones = {
        int(clave.removeprefix("regalo_")): str(valor)
        for clave, valor in formulario.items()
        if clave.startswith("regalo_") and clave.removeprefix("regalo_").isdigit()
    }
    try:
        jugador = obtener_jugador(sesion, regalingo, jugador_id)
        rellenar_votos(sesion, regalingo, jugador, elecciones)
    except ErrorPartida as e:
        return _formulario_votos(request, sesion, regalingo, jugador_id, str(e), elecciones)
    return _volver(regalingo)


# --- Revelación y podio ---


@router.post("/revelacion/mostrar")
def mostrar(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    regalo_id: Annotated[int, Form()],
):
    try:
        mostrar_regalo(sesion, regalingo, regalo_id)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/revelacion/revelar")
def revelar_regalo(
    request: Request,
    sesion: Sesion,
    ajustes: AjustesApp,
    regalingo: RegalingoAdmin,
    regalo_id: Annotated[int, Form()],
    dueno_id: Annotated[int, Form()],
):
    try:
        revelar(sesion, regalingo, regalo_id, dueno_id)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/trofeos/siguiente")
def siguiente_trofeo(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin):
    try:
        entregar_siguiente_trofeo(sesion, regalingo)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/tombola/empezar")
def empezar_la_tombola(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin):
    try:
        empezar_tombola(sesion, regalingo)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/tombola/sacado")
def premio_sacado(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin):
    try:
        marcar_sacado(sesion, regalingo)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/tombola/deshacer")
def deshacer_premio(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin):
    try:
        deshacer_sacado(sesion, regalingo)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)


@router.post("/podio/siguiente")
def siguiente_puesto(request: Request, sesion: Sesion, ajustes: AjustesApp, regalingo: RegalingoAdmin):
    try:
        mostrar_siguiente_puesto(sesion, regalingo)
    except ErrorPartida as e:
        return _panel(request, sesion, ajustes, regalingo, error=str(e))
    return _volver(regalingo)
