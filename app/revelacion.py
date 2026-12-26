"""Lógica de la revelación y de los premios (podio).

Revelación: el administrador va mostrando los regalos uno a uno. El dueño se
sabe si el regalo lo añadió un jugador, o si un solo jugador sin regalo pulsó
"Es el mío". Si no, se pregunta en voz alta y el administrador lo elige.

Premios: con todos los regalos identificados se calcula la clasificación y el
podio se muestra puesto a puesto, del último al primero.
"""

from dataclasses import dataclass

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.modelos import Estado, Jugador, Regalingo, Regalo, Voto
from app.partida import ErrorPartida, jugadores, regalos
from app.puntuacion import Fila, PuntosRegalo, clasificar, puntuar_regalo
from app.tombola import tombola
from app.trofeos import ceremonia


def _exigir_revelacion(regalingo: Regalingo) -> None:
    if regalingo.estado != Estado.REVELACION:
        raise ErrorPartida("No estamos en la revelación.")


def _regalo(sesion: Session, regalingo: Regalingo, regalo_id: int) -> Regalo:
    regalo = sesion.get(Regalo, regalo_id)
    if regalo is None or regalo.regalingo_id != regalingo.id:
        raise ErrorPartida("Ese regalo no existe.")
    return regalo


def regalo_revelando(sesion: Session, regalingo: Regalingo) -> Regalo | None:
    if regalingo.regalo_revelando_id is None:
        return None
    return sesion.get(Regalo, regalingo.regalo_revelando_id)


def siguiente_sin_revelar(sesion: Session, regalingo: Regalingo) -> Regalo | None:
    return next((g for g in regalos(sesion, regalingo) if not g.revelado), None)


def mostrar_regalo(sesion: Session, regalingo: Regalingo, regalo_id: int) -> None:
    """Pone un regalo en la pantalla (todavía sin decir de quién es, si no está revelado)."""
    _exigir_revelacion(regalingo)
    regalingo.regalo_revelando_id = _regalo(sesion, regalingo, regalo_id).id
    sesion.add(regalingo)
    sesion.commit()


def candidatos_dueno(sesion: Session, regalingo: Regalingo, regalo: Regalo) -> list[Jugador]:
    """Jugadores que pueden ser el dueño: los que aún no tienen regalo, más el dueño actual."""
    con_regalo = {g.propietario_id for g in regalos(sesion, regalingo) if g.id != regalo.id}
    return sorted(
        (j for j in jugadores(sesion, regalingo) if j.id not in con_regalo),
        key=lambda j: j.nombre.lower(),
    )


def dueno_propuesto(sesion: Session, regalingo: Regalingo, regalo: Regalo) -> tuple[Jugador | None, str]:
    """El dueño que se propone al revelar, y por qué. (None, motivo) si hay que preguntar."""
    if regalo.propietario_id is not None:
        return sesion.get(Jugador, regalo.propietario_id), "ya identificado"
    candidatos = {j.id: j for j in candidatos_dueno(sesion, regalingo, regalo)}
    reclamado = [
        candidatos[v.votante_id]
        for v in sesion.exec(select(Voto).where(Voto.regalo_id == regalo.id, Voto.es_mio)).all()
        if v.votante_id in candidatos
    ]
    if len(reclamado) == 1:
        return reclamado[0], "lo marcó como suyo"
    if len(reclamado) > 1:
        nombres = " y ".join(j.nombre for j in reclamado)
        return None, f"lo marcaron como suyo {nombres}: pregunta de quién es"
    return None, "nadie lo ha reclamado: pregunta de quién es"


def revelar(sesion: Session, regalingo: Regalingo, regalo_id: int, dueno_id: int) -> None:
    """Revela el regalo: queda asignado a su dueño y sus votos pasan a ser públicos."""
    _exigir_revelacion(regalingo)
    regalo = _regalo(sesion, regalingo, regalo_id)
    if dueno_id not in {j.id for j in candidatos_dueno(sesion, regalingo, regalo)}:
        raise ErrorPartida("Ese jugador ya tiene otro regalo.")
    regalo.propietario_id = dueno_id
    regalo.revelado = True
    regalingo.regalo_revelando_id = regalo.id
    sesion.add_all([regalo, regalingo])
    try:
        sesion.commit()
    except IntegrityError:
        sesion.rollback()
        raise ErrorPartida("Ese jugador ya tiene otro regalo.") from None


@dataclass
class VotoPublico:
    votante: Jugador
    votado: Jugador | None  # None si marcó «Es el mío»
    acierto: bool


def votos_del_regalo(sesion: Session, regalingo: Regalingo, regalo: Regalo) -> list[VotoPublico]:
    """Lo que votó cada uno para este regalo. Solo se muestra una vez revelado."""
    nombres = {j.id: j for j in jugadores(sesion, regalingo)}
    votos = sesion.exec(select(Voto).where(Voto.regalo_id == regalo.id)).all()
    lista = [
        VotoPublico(
            nombres[v.votante_id],
            nombres.get(v.votado_id),
            regalo.propietario_id is not None and v.votado_id == regalo.propietario_id,
        )
        for v in votos
        if v.votante_id != regalo.propietario_id
    ]
    return sorted(lista, key=lambda v: (not v.acierto, v.votante.nombre.lower()))


# --- Puntuación y podio ---


def puntos_por_regalo(sesion: Session, regalingo: Regalingo) -> dict[int, PuntosRegalo]:
    """Puntos de cada regalo revelado y con dueño (id del regalo → puntos)."""
    n_jugadores = len(jugadores(sesion, regalingo))
    resultado = {}
    for regalo in regalos(sesion, regalingo):
        if not regalo.revelado or regalo.propietario_id is None:
            continue
        votos = sesion.exec(select(Voto).where(Voto.regalo_id == regalo.id)).all()
        resultado[regalo.id] = puntuar_regalo(
            regalo.id,
            regalo.propietario_id,
            {v.votante_id: v.votado_id for v in votos},
            n_jugadores,
            regalingo.puntos_acierto,
            regalingo.puntos_dueno_max,
        )
    return resultado


def clasificacion(sesion: Session, regalingo: Regalingo) -> list[Fila]:
    ids = [j.id for j in jugadores(sesion, regalingo)]
    return clasificar(ids, list(puntos_por_regalo(sesion, regalingo).values()))


def puestos_del_podio(filas: list[Fila], top_n: int) -> list[int]:
    """Los puestos que salen en el podio, del último al primero (los empatados comparten puesto)."""
    return sorted({f.puesto for f in filas if f.puesto <= top_n}, reverse=True)


def mostrar_siguiente_puesto(sesion: Session, regalingo: Regalingo) -> None:
    if regalingo.estado != Estado.PREMIOS:
        raise ErrorPartida("No estamos en la entrega de premios.")
    total = len(puestos_del_podio(clasificacion(sesion, regalingo), regalingo.top_n))
    if regalingo.puestos_revelados >= total:
        raise ErrorPartida("Ya se han mostrado todos los puestos del podio.")
    regalingo.puestos_revelados += 1
    sesion.add(regalingo)
    sesion.commit()


@dataclass
class Podio:
    """Lo que se puede enseñar del podio en cada momento."""

    puestos: list[int]  # todos los puestos del podio, del último al primero
    visibles: set[int]  # los que ya se han mostrado
    filas: list[Fila]

    @property
    def completo(self) -> bool:
        return len(self.visibles) == len(self.puestos)

    @property
    def siguiente(self) -> int | None:
        return None if self.completo else self.puestos[len(self.visibles)]

    def filas_visibles(self) -> list[Fila]:
        return [f for f in self.filas if f.puesto in self.visibles]


def podio(sesion: Session, regalingo: Regalingo) -> Podio:
    filas = clasificacion(sesion, regalingo)
    puestos = puestos_del_podio(filas, regalingo.top_n)
    visibles = set(puestos[: regalingo.puestos_revelados])
    if regalingo.estado == Estado.FINALIZADO:
        visibles = set(puestos)
    return Podio(puestos, visibles, filas)


def contexto_resultados(sesion: Session, regalingo: Regalingo) -> dict:
    """Datos de la revelación y de los premios para las plantillas (panel, pantalla y móvil)."""
    lista_regalos = regalos(sesion, regalingo)
    contexto: dict = {
        "nombres": {j.id: j.nombre for j in jugadores(sesion, regalingo)},
        "n_revelados": sum(1 for g in lista_regalos if g.revelado),
        "n_regalos": len(lista_regalos),
    }
    if regalingo.estado == Estado.REVELACION:
        revelando = regalo_revelando(sesion, regalingo)
        contexto["revelando"] = revelando
        if revelando and revelando.revelado:
            contexto["votos_publicos"] = votos_del_regalo(sesion, regalingo, revelando)
            contexto["puntos_regalo"] = puntos_por_regalo(sesion, regalingo).get(revelando.id)
    elif regalingo.estado in (Estado.PREMIOS, Estado.FINALIZADO):
        contexto["podio"] = podio(sesion, regalingo)
        contexto["trofeos"] = ceremonia(sesion, regalingo)
        bolsa = tombola(sesion, regalingo)
        contexto["tombola"] = bolsa
        # La tómbola se juega después del podio y de los trofeos.
        contexto["en_tombola"] = bool(bolsa) and (
            regalingo.tombola_empezada or regalingo.estado == Estado.FINALIZADO
        )
    return contexto
