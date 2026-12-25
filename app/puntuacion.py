"""Puntuación, inspirada en Dixit.

Para cada regalo se cuenta cuántos jugadores, sin contar a su dueño, han
acertado de quién es:

- Si nadie lo acierta, nadie se lleva puntos por ese regalo.
- Cada uno de los que aciertan se lleva `puntos_acierto`.
- El dueño se lleva `puntos_dueno_max` si lo acierta una sola persona, y un
  punto menos por cada persona más que lo acierte (mínimo 0).
- Si lo aciertan todos, el dueño se lleva 0.

Este módulo no sabe nada de la base de datos: recibe los datos y calcula.
"""

from dataclasses import dataclass, field


@dataclass
class PuntosRegalo:
    regalo_id: int
    dueno_id: int
    acertantes: list[int]  # ids de los jugadores que acertaron
    puntos_por_acierto: int
    puntos_dueno: int


def puntuar_regalo(
    regalo_id: int,
    dueno_id: int,
    votos: dict[int, int | None],
    n_jugadores: int,
    puntos_acierto: int,
    puntos_dueno_max: int,
) -> PuntosRegalo:
    """`votos` es {id del votante: id del jugador votado (None si marcó «Es el mío»)}."""
    acertantes = sorted(v for v, votado in votos.items() if v != dueno_id and votado == dueno_id)
    k = len(acertantes)
    if k == 0:
        return PuntosRegalo(regalo_id, dueno_id, [], 0, 0)
    todos = k >= n_jugadores - 1
    puntos_dueno = 0 if todos else max(puntos_dueno_max - (k - 1), 0)
    return PuntosRegalo(regalo_id, dueno_id, acertantes, puntos_acierto, puntos_dueno)


@dataclass
class Fila:
    """Una fila de la clasificación."""

    jugador_id: int
    puntos_aciertos: int = 0
    puntos_dueno: int = 0
    aciertos: int = 0
    puesto: int = 0
    regalos_acertados: list[int] = field(default_factory=list)

    @property
    def puntos(self) -> int:
        return self.puntos_aciertos + self.puntos_dueno


def clasificar(jugadores: list[int], puntos: list[PuntosRegalo]) -> list[Fila]:
    """Suma los puntos de cada jugador y los ordena.

    Los empatados comparten puesto (1, 1, 3...): si hay empate, ganan todos.
    """
    filas = {j: Fila(j) for j in jugadores}
    for p in puntos:
        if p.dueno_id in filas:
            filas[p.dueno_id].puntos_dueno += p.puntos_dueno
        for j in p.acertantes:
            if j in filas:
                filas[j].aciertos += 1
                filas[j].puntos_aciertos += p.puntos_por_acierto
                filas[j].regalos_acertados.append(p.regalo_id)
    ordenadas = sorted(filas.values(), key=lambda f: (-f.puntos, -f.aciertos))
    for i, fila in enumerate(ordenadas):
        anterior = ordenadas[i - 1] if i else None
        fila.puesto = anterior.puesto if anterior and anterior.puntos == fila.puntos else i + 1
    return ordenadas
