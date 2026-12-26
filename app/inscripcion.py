"""Lógica de la fase de inscripción: jugadores y regalos."""

import secrets
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.fotos import borrar_fotos, guardar_foto
from app.modelos import Estado, Jugador, Regalingo, Regalo, SubidoPor, TipoJugador
from app.partida import ErrorPartida

LARGO_MAX_NOMBRE = 30


def _exigir_inscripcion(regalingo: Regalingo) -> None:
    if regalingo.estado != Estado.INSCRIPCION:
        raise ErrorPartida("La inscripción ya está cerrada.")


def _limpiar_nombre(nombre: str) -> str:
    nombre = " ".join(nombre.split())
    if not nombre:
        raise ErrorPartida("Escribe un nombre.")
    if len(nombre) > LARGO_MAX_NOMBRE:
        raise ErrorPartida(f"El nombre es demasiado largo (máximo {LARGO_MAX_NOMBRE} letras).")
    return nombre


def _guardar_jugador(sesion: Session, jugador: Jugador) -> Jugador:
    sesion.add(jugador)
    try:
        sesion.commit()
    except IntegrityError:
        sesion.rollback()
        raise ErrorPartida(
            f"Ya hay alguien llamado «{jugador.nombre}». "
            "Usa otro nombre, por ejemplo con la inicial del apellido."
        ) from None
    sesion.refresh(jugador)
    return jugador


# --- Jugadores ---


def unir_jugador_movil(sesion: Session, regalingo: Regalingo, nombre: str) -> Jugador:
    """Un jugador se une desde el móvil. Su token va en una cookie."""
    _exigir_inscripcion(regalingo)
    jugador = Jugador(
        regalingo_id=regalingo.id,
        nombre=_limpiar_nombre(nombre),
        tipo=TipoJugador.MOVIL,
        token=secrets.token_urlsafe(16),
    )
    return _guardar_jugador(sesion, jugador)


def alta_jugador_papel(sesion: Session, regalingo: Regalingo, nombre: str) -> Jugador:
    """El administrador da de alta a un jugador sin móvil."""
    _exigir_inscripcion(regalingo)
    jugador = Jugador(
        regalingo_id=regalingo.id, nombre=_limpiar_nombre(nombre), tipo=TipoJugador.PAPEL
    )
    return _guardar_jugador(sesion, jugador)


def obtener_jugador(sesion: Session, regalingo: Regalingo, jugador_id: int) -> Jugador:
    jugador = sesion.get(Jugador, jugador_id)
    if jugador is None or jugador.regalingo_id != regalingo.id:
        raise ErrorPartida("Ese jugador no existe.")
    return jugador


def jugador_por_token(sesion: Session, regalingo: Regalingo, token: str | None) -> Jugador | None:
    if not token:
        return None
    consulta = select(Jugador).where(Jugador.regalingo_id == regalingo.id, Jugador.token == token)
    return sesion.exec(consulta).first()


# --- Recuperar el acceso ---


def crear_enlace_recuperacion(sesion: Session, regalingo: Regalingo, jugador_id: int) -> Jugador:
    """Prepara un enlace de un solo uso para que un jugador entre desde otro navegador.

    Sirve si cambia de móvil o de navegador, o borra las cookies. Uno nuevo anula
    el anterior. Los jugadores en papel no tienen acceso desde el móvil.
    """
    jugador = obtener_jugador(sesion, regalingo, jugador_id)
    if jugador.tipo != TipoJugador.MOVIL:
        raise ErrorPartida(f"{jugador.nombre} juega en papel: no tiene acceso desde el móvil.")
    jugador.token_recuperacion = secrets.token_urlsafe(16)
    sesion.add(jugador)
    sesion.commit()
    sesion.refresh(jugador)
    return jugador


def jugador_por_recuperacion(sesion: Session, regalingo: Regalingo, token: str) -> Jugador | None:
    consulta = select(Jugador).where(
        Jugador.regalingo_id == regalingo.id, Jugador.token_recuperacion == token
    )
    return sesion.exec(consulta).first()


def recuperar_acceso(sesion: Session, regalingo: Regalingo, token: str) -> Jugador:
    """Gasta el enlace de recuperación y da al jugador un token nuevo para la cookie.

    El token viejo deja de valer: el navegador anterior pierde el acceso, por si
    el móvil lo tiene ahora otra persona.
    """
    jugador = jugador_por_recuperacion(sesion, regalingo, token)
    if jugador is None:
        raise ErrorPartida("Este enlace ya se ha usado o ha caducado. Pide otro al administrador.")
    jugador.token = secrets.token_urlsafe(16)
    jugador.token_recuperacion = None
    sesion.add(jugador)
    sesion.commit()
    sesion.refresh(jugador)
    return jugador


def renombrar_jugador(sesion: Session, regalingo: Regalingo, jugador_id: int, nombre: str) -> None:
    jugador = obtener_jugador(sesion, regalingo, jugador_id)
    jugador.nombre = _limpiar_nombre(nombre)
    _guardar_jugador(sesion, jugador)


def borrar_jugador(
    sesion: Session, regalingo: Regalingo, jugador_id: int, carpeta_fotos: Path
) -> None:
    """Borra un jugador y, si lo añadió él, también su regalo."""
    _exigir_inscripcion(regalingo)
    jugador = obtener_jugador(sesion, regalingo, jugador_id)
    suyo = regalo_anadido_por(sesion, jugador)
    if suyo:
        _borrar_regalo(sesion, suyo, carpeta_fotos)
    sesion.delete(jugador)
    sesion.commit()


# --- Regalos ---


def regalo_anadido_por(sesion: Session, jugador: Jugador) -> Regalo | None:
    """El regalo que añadió el propio jugador, si lo hizo."""
    consulta = select(Regalo).where(
        Regalo.propietario_id == jugador.id, Regalo.subido_por == SubidoPor.JUGADOR
    )
    return sesion.exec(consulta).first()


def obtener_regalo(sesion: Session, regalingo: Regalingo, regalo_id: int) -> Regalo:
    regalo = sesion.get(Regalo, regalo_id)
    if regalo is None or regalo.regalingo_id != regalingo.id:
        raise ErrorPartida("Ese regalo no existe.")
    return regalo


def anadir_regalos_admin(
    sesion: Session,
    regalingo: Regalingo,
    fotos: list[bytes],
    sin_foto: int,
    carpeta_fotos: Path,
    tamano_max_mb: int,
) -> int:
    """El administrador añade regalos: uno por cada foto, más `sin_foto` regalos sin foto.

    Si alguna foto no vale, no se añade ninguno. Devuelve cuántos se han añadido.
    """
    _exigir_inscripcion(regalingo)
    if sin_foto < 0:
        raise ErrorPartida("El número de regalos sin foto no puede ser negativo.")
    if not fotos and not sin_foto:
        raise ErrorPartida("Elige alguna foto o indica cuántos regalos sin foto quieres añadir.")
    guardadas: list[tuple[str, str]] = []
    try:
        for datos in fotos:
            guardadas.append(guardar_foto(datos, carpeta_fotos, tamano_max_mb))
    except Exception:
        for nombres in guardadas:
            borrar_fotos(carpeta_fotos, *nombres)
        raise
    for foto, miniatura in guardadas:
        sesion.add(
            Regalo(regalingo_id=regalingo.id, subido_por=SubidoPor.ADMIN, foto=foto, miniatura=miniatura)
        )
    for _ in range(sin_foto):
        sesion.add(Regalo(regalingo_id=regalingo.id, subido_por=SubidoPor.ADMIN))
    sesion.commit()
    return len(guardadas) + sin_foto


def guardar_regalo_jugador(
    sesion: Session,
    regalingo: Regalingo,
    jugador: Jugador,
    foto: bytes | None,
    carpeta_fotos: Path,
    tamano_max_mb: int,
) -> Regalo:
    """El jugador añade su propio regalo (o cambia su foto). Queda identificado en secreto."""
    _exigir_inscripcion(regalingo)
    nombres = guardar_foto(foto, carpeta_fotos, tamano_max_mb) if foto else (None, None)
    regalo = regalo_anadido_por(sesion, jugador)
    if regalo is None:
        regalo = Regalo(
            regalingo_id=regalingo.id, subido_por=SubidoPor.JUGADOR, propietario_id=jugador.id
        )
    else:
        borrar_fotos(carpeta_fotos, regalo.foto, regalo.miniatura)
    regalo.foto, regalo.miniatura = nombres
    sesion.add(regalo)
    sesion.commit()
    sesion.refresh(regalo)
    return regalo


def borrar_regalo(sesion: Session, regalingo: Regalingo, regalo_id: int, carpeta_fotos: Path) -> None:
    _exigir_inscripcion(regalingo)
    _borrar_regalo(sesion, obtener_regalo(sesion, regalingo, regalo_id), carpeta_fotos)
    sesion.commit()


def _borrar_regalo(sesion: Session, regalo: Regalo, carpeta_fotos: Path) -> None:
    borrar_fotos(carpeta_fotos, regalo.foto, regalo.miniatura)
    sesion.delete(regalo)
