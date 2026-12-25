"""Lógica de la fase de votación.

Reglas:
- Cada jugador vota de quién cree que es cada regalo, salvo el que añadió él mismo.
- Cada nombre se usa una sola vez. Elegir un nombre ya usado en otro regalo lo
  mueve: el otro regalo queda pendiente.
- Quien no añadió su regalo puede marcar uno, y solo uno, como "Es el mío".
  El botón sale en todos los regalos: si solo saliera en los que añadió el
  administrador, se sabría cuáles añadieron los jugadores.
- Los votos son secretos: el administrador solo ve si falta alguno.
"""

from dataclasses import dataclass

from sqlmodel import Session, select

from app.inscripcion import regalo_anadido_por
from app.modelos import Estado, Jugador, Regalingo, Regalo, TipoJugador, Voto, ahora
from app.partida import ErrorPartida, jugadores, regalos

ES_MIO = "mio"  # valor de la elección "Es el mío" en los formularios


def _exigir_votacion(regalingo: Regalingo) -> None:
    if regalingo.estado != Estado.VOTACION:
        raise ErrorPartida("La votación está cerrada.")


def regalos_a_votar(sesion: Session, regalingo: Regalingo, jugador: Jugador) -> list[Regalo]:
    """Los regalos que tiene que votar el jugador, por número: todos menos el que añadió él."""
    suyo = regalo_anadido_por(sesion, jugador)
    return [g for g in regalos(sesion, regalingo) if suyo is None or g.id != suyo.id]


def puede_decir_es_mio(sesion: Session, jugador: Jugador) -> bool:
    """Solo quien no añadió su propio regalo (si lo añadió, ese regalo no le sale)."""
    return regalo_anadido_por(sesion, jugador) is None


def votos_de(sesion: Session, jugador: Jugador) -> dict[int, Voto]:
    """Votos del jugador, por id del regalo."""
    votos = sesion.exec(select(Voto).where(Voto.votante_id == jugador.id)).all()
    return {v.regalo_id: v for v in votos}


def regalo_por_numero(sesion: Session, regalingo: Regalingo, numero: int) -> Regalo:
    consulta = select(Regalo).where(Regalo.regalingo_id == regalingo.id, Regalo.numero == numero)
    regalo = sesion.exec(consulta).first()
    if regalo is None:
        raise ErrorPartida(f"No hay ningún regalo con el número {numero}.")
    return regalo


def _votado(sesion: Session, regalingo: Regalingo, jugador: Jugador, eleccion: str) -> int:
    """Valida que la elección es otro jugador del regalingo y devuelve su id."""
    try:
        votado = sesion.get(Jugador, int(eleccion))
    except ValueError:
        votado = None
    if votado is None or votado.regalingo_id != regalingo.id:
        raise ErrorPartida("Ese jugador no existe.")
    if votado.id == jugador.id:
        raise ErrorPartida("No puedes votarte a ti mismo.")
    return votado.id


def votar(
    sesion: Session,
    regalingo: Regalingo,
    jugador: Jugador,
    regalo: Regalo,
    eleccion: str,
    por_admin: bool = False,
) -> list[Regalo]:
    """Vota un regalo: `eleccion` es el id del jugador votado o ES_MIO.

    Si ese nombre (o el "Es el mío") estaba en otro regalo, se mueve a este.
    Devuelve los regalos que han quedado pendientes por el cambio.
    """
    _exigir_votacion(regalingo)
    if regalo.id not in {g.id for g in regalos_a_votar(sesion, regalingo, jugador)}:
        raise ErrorPartida("No puedes votar ese regalo.")
    votos = votos_de(sesion, jugador)

    if eleccion == ES_MIO:
        if not puede_decir_es_mio(sesion, jugador):
            raise ErrorPartida("Tu regalo lo añadiste tú: no te sale para votar.")
        votado_id = None
        movidos = [v for v in votos.values() if v.es_mio and v.regalo_id != regalo.id]
    else:
        votado_id = _votado(sesion, regalingo, jugador, eleccion)
        movidos = [v for v in votos.values() if v.votado_id == votado_id and v.regalo_id != regalo.id]

    anterior = votos.get(regalo.id)
    if not por_admin:
        cambiado = anterior is not None and (anterior.es_mio, anterior.votado_id) != (
            eleccion == ES_MIO,
            votado_id,
        )
        jugador.cambios_voto += len(movidos) + (1 if cambiado else 0)
        sesion.add(jugador)
    pendientes = [sesion.get(Regalo, v.regalo_id) for v in movidos]
    for voto in movidos:
        sesion.delete(voto)
    sesion.flush()

    voto = votos.get(regalo.id) or Voto(
        regalingo_id=regalingo.id, votante_id=jugador.id, regalo_id=regalo.id
    )
    voto.es_mio = eleccion == ES_MIO
    voto.votado_id = votado_id
    voto.introducido_por_admin = por_admin
    voto.actualizado_en = ahora()
    sesion.add(voto)
    sesion.commit()
    return pendientes


def siguiente_pendiente(
    sesion: Session, regalingo: Regalingo, jugador: Jugador, despues_de: int = 0
) -> Regalo | None:
    """El siguiente regalo sin votar después del número dado; si no hay, el primero sin votar."""
    votos = votos_de(sesion, jugador)
    pendientes = [g for g in regalos_a_votar(sesion, regalingo, jugador) if g.id not in votos]
    for regalo in pendientes:
        if regalo.numero > despues_de:
            return regalo
    return pendientes[0] if pendientes else None


def rellenar_votos(
    sesion: Session, regalingo: Regalingo, jugador: Jugador, elecciones: dict[int, str]
) -> None:
    """El administrador introduce votos de un jugador: `elecciones` es {id del regalo: elección}.

    - Jugador en papel: se sustituyen todos sus votos por los del formulario.
    - Jugador con móvil: solo se añaden los que le faltan; sus votos no se tocan.
    Una elección vacía deja el regalo sin votar.
    """
    _exigir_votacion(regalingo)
    a_votar = {g.id: g for g in regalos_a_votar(sesion, regalingo, jugador)}
    existentes = votos_de(sesion, jugador)
    completo = jugador.tipo == TipoJugador.PAPEL

    nuevos: dict[int, str] = {}
    for regalo_id, eleccion in elecciones.items():
        if regalo_id not in a_votar:
            raise ErrorPartida("Ese regalo no se puede votar.")
        if not completo and regalo_id in existentes:
            raise ErrorPartida("Ese regalo ya estaba votado.")
        if eleccion:
            nuevos[regalo_id] = eleccion

    # Comprobar que no se repite ningún nombre (ni el "Es el mío").
    ya_usados = set() if completo else {v.votado_id or ES_MIO for v in existentes.values()}
    vistos: dict[str, list[int]] = {}
    for regalo_id, eleccion in nuevos.items():
        clave = ES_MIO if eleccion == ES_MIO else str(_votado(sesion, regalingo, jugador, eleccion))
        vistos.setdefault(clave, []).append(a_votar[regalo_id].numero)
    for clave, numeros in vistos.items():
        nombre = "«Es el mío»" if clave == ES_MIO else sesion.get(Jugador, int(clave)).nombre
        if len(numeros) > 1:
            lista = ", ".join(str(n) for n in sorted(numeros))
            raise ErrorPartida(f"{nombre} está en varios regalos ({lista}): cada nombre solo una vez.")
        if (ES_MIO if clave == ES_MIO else int(clave)) in ya_usados:
            raise ErrorPartida(f"{jugador.nombre} ya ha usado {nombre} en otro regalo.")
    if ES_MIO in vistos and not puede_decir_es_mio(sesion, jugador):
        raise ErrorPartida(f"{jugador.nombre} añadió su regalo: no puede marcar otro como suyo.")

    if completo:
        for voto in existentes.values():
            sesion.delete(voto)
        sesion.flush()
    for regalo_id, eleccion in nuevos.items():
        es_mio = eleccion == ES_MIO
        sesion.add(
            Voto(
                regalingo_id=regalingo.id,
                votante_id=jugador.id,
                regalo_id=regalo_id,
                es_mio=es_mio,
                votado_id=None if es_mio else int(eleccion),
                introducido_por_admin=True,
            )
        )
    sesion.commit()


@dataclass
class EstadoJugador:
    """Lo que ve el administrador de cada jugador: si falta algún voto, nunca a quién ha votado."""

    jugador: Jugador
    completos: set[int]  # ids de los regalos que ya no tiene pendientes
    faltan: int


def estado_votos(sesion: Session, regalingo: Regalingo) -> list[EstadoJugador]:
    """El regalo que añadió cada jugador cuenta como completo: así no se delata cuál es."""
    todos = regalos(sesion, regalingo)
    estado = []
    for jugador in jugadores(sesion, regalingo):
        completos = set(votos_de(sesion, jugador))
        suyo = regalo_anadido_por(sesion, jugador)
        if suyo:
            completos.add(suyo.id)
        estado.append(EstadoJugador(jugador, completos, len(todos) - len(completos)))
    return estado
