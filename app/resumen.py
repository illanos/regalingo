"""Resumen final de la partida de cada jugador: lo que se enseña en sus tarjetas.

Se ve al terminar la partida. Todo lo que aparece ya es público en ese momento
(los votos se muestran en la revelación), salvo que cada uno ve solo el suyo.
"""

from collections import Counter
from dataclasses import dataclass, field

from sqlmodel import Session, select

from app.animales import Animal, animal_del_puesto
from app.modelos import Estado, Jugador, Regalingo, Regalo, Voto
from app.partida import jugadores, regalos
from app.puntuacion import Fila
from app.revelacion import clasificacion, puntos_por_regalo
from app.tombola import Turno, tombola
from app.trofeos import TipoTrofeo, ceremonia
from app.votacion import votos_de


@dataclass
class Adivinanza:
    """Lo que votó el jugador para un regalo que no era suyo."""

    regalo: Regalo
    dueno: str
    votado: str | None  # None si no votó (o dijo «Es el mío»)
    dijo_es_mio: bool
    acierto: bool


@dataclass
class MiRegalo:
    regalo: Regalo
    acertantes: list[str]
    sospechosos: list[tuple[str, int]]  # a quién se lo atribuyeron los que fallaron, y cuántos
    n_votantes: int  # cuántos podían votarlo (todos menos el dueño)
    puntos: int


@dataclass
class Resumen:
    jugador: Jugador
    fila: Fila
    n_jugadores: int
    top_n: int
    adivinanzas: list[Adivinanza] = field(default_factory=list)
    mi_regalo: MiRegalo | None = None
    trofeos: list[tuple[TipoTrofeo, str]] = field(default_factory=list)
    premios: Turno | None = None
    hay_tombola: bool = False

    @property
    def aciertos(self) -> int:
        return sum(1 for a in self.adivinanzas if a.acierto)

    @property
    def en_el_podio(self) -> bool:
        return self.fila.puesto <= self.top_n

    @property
    def animal(self) -> Animal:
        return animal_del_puesto(self.fila.puesto)

    @property
    def frase_puesto(self) -> str:
        if self.fila.puesto == 1:
            return "¡Has ganado el Regalingo!"
        if self.en_el_podio:
            return "¡Al podio!"
        if self.fila.puesto == self.n_jugadores:
            return "Lo importante es participar… ¡y los regalos!"
        return "¡Buena partida!"

    @property
    def frase_aciertos(self) -> str:
        total = len(self.adivinanzas)
        if not total:
            return ""
        if self.aciertos == total:
            return "¡Pleno! Lo sabes todo de esta gente 🔮"
        if self.aciertos == 0:
            return "Ni uno… ¡qué bien se esconden! 🙈"
        if self.aciertos * 2 >= total:
            return "¡Tienes buen ojo! 👀"
        return "Algo has olido 👃"

    @property
    def frase_regalo(self) -> str:
        if self.mi_regalo is None:
            return ""
        k, n = len(self.mi_regalo.acertantes), self.mi_regalo.n_votantes
        if k == 0:
            return "¡Nadie te descubrió! 🕵️"
        if k == 1:
            return "Solo una persona te pilló 🤫"
        if k >= n:
            return "Todo el mundo sabía que era tuyo 😅"
        return "Te conocen bien… 😏"


def resumen_jugador(sesion: Session, regalingo: Regalingo, jugador: Jugador) -> Resumen:
    nombres = {j.id: j.nombre for j in jugadores(sesion, regalingo)}
    filas = clasificacion(sesion, regalingo)
    fila = next(f for f in filas if f.jugador_id == jugador.id)
    resumen = Resumen(jugador, fila, len(filas), regalingo.top_n)

    votos = votos_de(sesion, jugador)
    for g in regalos(sesion, regalingo):
        if g.propietario_id == jugador.id or g.propietario_id is None:
            continue
        v = votos.get(g.id)
        resumen.adivinanzas.append(
            Adivinanza(
                regalo=g,
                dueno=nombres.get(g.propietario_id, "?"),
                votado=nombres.get(v.votado_id) if v and v.votado_id else None,
                dijo_es_mio=bool(v and v.es_mio),
                acierto=bool(v and v.votado_id == g.propietario_id),
            )
        )

    suyo = next((g for g in regalos(sesion, regalingo) if g.propietario_id == jugador.id), None)
    if suyo is not None:
        puntos = puntos_por_regalo(sesion, regalingo).get(suyo.id)
        acertantes = [nombres[j] for j in puntos.acertantes] if puntos else []
        sospechosos = Counter(
            nombres[v.votado_id]
            for v in sesion.exec(select(Voto).where(Voto.regalo_id == suyo.id))
            if v.votante_id != jugador.id and v.votado_id is not None and v.votado_id != jugador.id
        )
        resumen.mi_regalo = MiRegalo(
            suyo,
            sorted(acertantes, key=str.lower),
            sorted(sospechosos.items(), key=lambda x: (-x[1], x[0].lower())),
            len(nombres) - 1,
            puntos.puntos_dueno if puntos else 0,
        )

    resumen.trofeos = ceremonia(sesion, regalingo).de_jugador(jugador.id)
    bolsa = tombola(sesion, regalingo)
    resumen.hay_tombola = bolsa is not None
    resumen.premios = bolsa.de_jugador(jugador.id) if bolsa else None
    return resumen



# --- Pase de resúmenes en la pantalla de juego ---


def orden_del_pase(sesion: Session, regalingo: Regalingo) -> list[int]:
    """Jugadores en el orden del pase: del último puesto al primero, para acabar con quien gana."""
    return [f.jugador_id for f in reversed(clasificacion(sesion, regalingo))]


def poner_en_pantalla(sesion: Session, regalingo: Regalingo, jugador_id: int | None) -> None:
    """Enseña en la pantalla de juego el resumen de un jugador (None para quitarlo)."""
    from app.partida import ErrorPartida

    if regalingo.estado != Estado.FINALIZADO:
        raise ErrorPartida("Los resúmenes se ven al terminar la partida.")
    if jugador_id is not None:
        jugador = sesion.get(Jugador, jugador_id)
        if jugador is None or jugador.regalingo_id != regalingo.id:
            raise ErrorPartida("Ese jugador no existe.")
    regalingo.resumen_en_pantalla = jugador_id
    sesion.add(regalingo)
    sesion.commit()


def siguiente_en_pantalla(sesion: Session, regalingo: Regalingo) -> None:
    """Pasa al resumen del siguiente jugador del pase; después del último, se quita."""
    orden = orden_del_pase(sesion, regalingo)
    actual = regalingo.resumen_en_pantalla
    if actual not in orden:
        siguiente = orden[0] if orden else None
    else:
        i = orden.index(actual) + 1
        siguiente = orden[i] if i < len(orden) else None
    poner_en_pantalla(sesion, regalingo, siguiente)
