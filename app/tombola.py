"""Tómbola: reparto de los premios físicos y turnos para sacarlos de la bolsa.

Se saca por rondas: los premios de cada jugador se dividen en tandas (como
mucho 3, para que la entrega no se haga larga: 12 premios = 4 + 4 + 4) y en
cada ronda, cada jugador al que aún le quedan tandas saca una, por orden de
clasificación. Así nadie espera mucho y la tómbola dura como mucho 3 rondas.

Reglas (con X premios, J jugadores y T trofeos; cada trofeo de cada jugador
cuenta como uno, así que un trofeo compartido da premios a cada ganador):

1. Si X < J, todos los premios van al podio.
2. Si J ≤ X < T, cada jugador con trofeos recibe 1 premio por ellos y el resto
   va al podio.
3. Si no, los trofeos se llevan el (100 − porcentaje_podio) % de los premios,
   a partes iguales y al menos 1 por trofeo; el resto va al podio.
4. El podio se reparte en proporción N, N−1, …, 1 (N = puestos del podio),
   redondeando hacia abajo; lo que sobra, uno a uno para los primeros puestos.
   Los empatados suman los premios de los puestos que ocupan y se los reparten
   a partes iguales; si sobra alguno, se sortea entre ellos.

La primera parte del módulo no sabe nada de la base de datos.
"""

import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field


MAX_TANDAS = 3


def tandas(n_premios: int, maximo: int = MAX_TANDAS) -> list[int]:
    """Divide los premios de un jugador en tandas lo más iguales posible, las grandes
    primero: 12 → [4, 4, 4], 10 → [4, 3, 3], 2 → [1, 1]."""
    n = min(maximo, n_premios)
    if n <= 0:
        return []
    base, sobra = divmod(n_premios, n)
    return [base + 1 if i < sobra else base for i in range(n)]


@dataclass(frozen=True)
class Premios:
    podio: int = 0
    trofeos: int = 0

    @property
    def total(self) -> int:
        return self.podio + self.trofeos


def premios_por_puesto(n_premios: int, n_puestos: int) -> list[int]:
    """Premios de cada posición del podio (1.ª, 2.ª…), en proporción N, N−1, …, 1."""
    if n_puestos <= 0:
        return []
    pesos = list(range(n_puestos, 0, -1))
    suma = sum(pesos)
    reparto = [n_premios * p // suma for p in pesos]
    for i in range(n_premios - sum(reparto)):
        reparto[i % n_puestos] += 1
    return reparto


def premios_del_podio(
    n_premios: int, puestos: dict[int, int], top_n: int, azar: random.Random
) -> dict[int, int]:
    """Reparte premios entre los del podio. `puestos` = {jugador: puesto}, con empates (1, 1, 3…)."""
    n = min(top_n, len(puestos))
    por_posicion = premios_por_puesto(n_premios, n)
    grupos: dict[int, list[int]] = defaultdict(list)
    for jugador, puesto in puestos.items():
        if puesto <= n:
            grupos[puesto].append(jugador)
    resultado: dict[int, int] = {}
    for puesto, grupo in grupos.items():
        grupo.sort()
        total = sum(por_posicion[puesto - 1 : puesto - 1 + len(grupo)])
        base, sobra = divmod(total, len(grupo))
        afortunados = set(azar.sample(grupo, sobra))
        for jugador in grupo:
            resultado[jugador] = base + (1 if jugador in afortunados else 0)
    return resultado


def repartir_premios(
    n_premios: int,
    puestos: dict[int, int],
    top_n: int,
    trofeos_por_jugador: dict[int, int],
    porcentaje_podio: int,
    azar: random.Random | None = None,
) -> dict[int, Premios]:
    """Premios de cada jugador (del podio y de los trofeos). Se reparten todos."""
    azar = azar or random.SystemRandom()
    n_jugadores = len(puestos)
    trofeos = {j: n for j, n in trofeos_por_jugador.items() if n > 0 and j in puestos}
    n_trofeos = sum(trofeos.values())

    por_trofeos: dict[int, int] = {}
    if n_premios <= 0:
        return {j: Premios() for j in puestos}
    if n_premios < n_jugadores or n_trofeos == 0:
        pass
    elif n_premios < n_trofeos:
        por_trofeos = dict.fromkeys(trofeos, 1)
    else:
        presupuesto = n_premios * (100 - porcentaje_podio) // 100
        por_trofeo = max(1, presupuesto // n_trofeos)
        por_trofeos = {j: n * por_trofeo for j, n in trofeos.items()}

    para_el_podio = n_premios - sum(por_trofeos.values())
    del_podio = premios_del_podio(para_el_podio, puestos, top_n, azar)
    return {j: Premios(del_podio.get(j, 0), por_trofeos.get(j, 0)) for j in puestos}


# --- Base de datos ---

from sqlmodel import Session, delete, select  # noqa: E402

from app.modelos import Estado, Jugador, Regalingo, Reparto, Trofeo  # noqa: E402


def calcular_reparto(sesion: Session, regalingo: Regalingo) -> None:
    """Calcula y guarda lo que le toca a cada uno (sin commit). Sustituye el reparto anterior."""
    from app.revelacion import clasificacion

    sesion.exec(delete(Reparto).where(Reparto.regalingo_id == regalingo.id))
    regalingo.tombola_empezada = False
    sesion.add(regalingo)
    if regalingo.n_premios <= 0:
        return
    filas = clasificacion(sesion, regalingo)
    trofeos = Counter(
        t.jugador_id for t in sesion.exec(select(Trofeo).where(Trofeo.regalingo_id == regalingo.id))
    )
    premios = repartir_premios(
        regalingo.n_premios,
        {f.jugador_id: f.puesto for f in filas},
        regalingo.top_n,
        dict(trofeos),
        regalingo.porcentaje_podio,
    )
    nombres = {j.id: j.nombre.lower() for j in sesion.exec(select(Jugador).where(Jugador.regalingo_id == regalingo.id))}
    con_premios = sorted(
        (f for f in filas if premios[f.jugador_id].total > 0),
        key=lambda f: (f.puesto, nombres.get(f.jugador_id, "")),
    )
    for orden, f in enumerate(con_premios, start=1):
        p = premios[f.jugador_id]
        sesion.add(
            Reparto(
                regalingo_id=regalingo.id,
                jugador_id=f.jugador_id,
                premios_podio=p.podio,
                premios_trofeos=p.trofeos,
                orden=orden,
            )
        )


@dataclass
class Turno:
    """Lo que le toca a un jugador en la tómbola y cuántos premios lleva sacados.

    Los premios se sacan por tandas (ver `tandas`). `sacados` cuenta premios, no tandas.
    """

    jugador_id: int
    nombre: str
    premios_podio: int
    premios_trofeos: int
    sacados: int
    orden: int

    @property
    def total(self) -> int:
        return self.premios_podio + self.premios_trofeos

    @property
    def completo(self) -> bool:
        return self.sacados >= self.total

    @property
    def tandas(self) -> list[int]:
        return tandas(self.total)

    @property
    def n_tandas(self) -> int:
        return len(self.tandas)

    def _limites(self) -> list[int]:
        """Premios sacados al terminar cada tanda: [4, 8, 12] para 4 + 4 + 4."""
        limites, suma = [], 0
        for n in self.tandas:
            suma += n
            limites.append(suma)
        return limites

    @property
    def tandas_sacadas(self) -> int:
        return sum(1 for limite in self._limites() if limite <= self.sacados)

    @property
    def tanda(self) -> int:
        """Cuántos premios saca en su siguiente tanda (0 si ya los tiene todos)."""
        limites = self._limites()
        hechas = self.tandas_sacadas
        return limites[hechas] - self.sacados if hechas < len(limites) else 0

    @property
    def tandas_empezadas(self) -> int:
        """Tandas de las que ya ha sacado algo (cuenta una a medias, de antes de las tandas)."""
        return sum(1 for limite in [0] + self._limites()[:-1] if limite < self.sacados)

    @property
    def ultima_tanda(self) -> int:
        """Cuántos premios sacó en su última tanda (para deshacerla)."""
        anteriores = [0] + [limite for limite in self._limites() if limite < self.sacados]
        return self.sacados - anteriores[-1]


@dataclass
class Tombola:
    """La tómbola se juega por rondas: en cada ronda, cada jugador al que aún le
    quedan tandas saca una, por orden de clasificación."""

    turnos: list[Turno] = field(default_factory=list)

    def cola(self) -> list[tuple[int, Turno]]:
        """Las tandas que quedan por sacar, en orden: (ronda, jugador)."""
        pendientes = [
            (ronda, t) for t in self.turnos for ronda in range(t.tandas_sacadas + 1, t.n_tandas + 1)
        ]
        return sorted(pendientes, key=lambda x: (x[0], x[1].orden))

    @property
    def actual(self) -> Turno | None:
        cola = self.cola()
        return cola[0][1] if cola else None

    @property
    def ronda_actual(self) -> int:
        cola = self.cola()
        return cola[0][0] if cola else self.n_rondas

    @property
    def n_rondas(self) -> int:
        return max((t.n_tandas for t in self.turnos), default=0)

    @property
    def completa(self) -> bool:
        return self.actual is None

    @property
    def total_premios(self) -> int:
        return sum(t.total for t in self.turnos)

    @property
    def sacados(self) -> int:
        return sum(t.sacados for t in self.turnos)

    @property
    def quedan(self) -> int:
        return self.total_premios - self.sacados

    def en_esta_ronda(self) -> list[Turno]:
        """Quién saca después del actual en esta misma ronda."""
        ronda = self.ronda_actual
        return [t for r, t in self.cola()[1:] if r == ronda]

    def siguiente_ronda(self) -> list[Turno]:
        ronda = self.ronda_actual + 1
        return [t for r, t in self.cola() if r == ronda]

    def de_jugador(self, jugador_id: int) -> Turno | None:
        return next((t for t in self.turnos if t.jugador_id == jugador_id), None)

    def antes_que(self, jugador_id: int) -> int:
        """Cuántos turnos faltan para que le toque a este jugador (0 si le toca ya)."""
        for i, (_, t) in enumerate(self.cola()):
            if t.jugador_id == jugador_id:
                return i
        return 0

    def ultimo_sacado(self) -> Turno | None:
        """El jugador que sacó la última tanda (para poder deshacerla)."""
        sacados = [(ronda, t) for t in self.turnos for ronda in range(1, t.tandas_empezadas + 1)]
        return max(sacados, key=lambda x: (x[0], x[1].orden))[1] if sacados else None


def tombola(sesion: Session, regalingo: Regalingo) -> Tombola | None:
    """La tómbola de la partida, o None si no hay premios que repartir."""
    if regalingo.n_premios <= 0:
        return None
    nombres = {j.id: j.nombre for j in sesion.exec(select(Jugador).where(Jugador.regalingo_id == regalingo.id))}
    filas = sesion.exec(
        select(Reparto).where(Reparto.regalingo_id == regalingo.id).order_by(Reparto.orden)
    ).all()
    if not filas:
        return None
    return Tombola(
        [
            Turno(r.jugador_id, nombres.get(r.jugador_id, "?"), r.premios_podio, r.premios_trofeos, r.sacados, r.orden)
            for r in filas
        ]
    )


def _exigir_tombola(sesion: Session, regalingo: Regalingo) -> Tombola:
    from app.partida import ErrorPartida

    if regalingo.estado != Estado.PREMIOS:
        raise ErrorPartida("No estamos en la entrega de premios.")
    t = tombola(sesion, regalingo)
    if t is None:
        raise ErrorPartida("En este regalingo no hay tómbola.")
    return t


def empezar_tombola(sesion: Session, regalingo: Regalingo) -> None:
    from app.partida import ErrorPartida
    from app.revelacion import podio
    from app.trofeos import ceremonia

    _exigir_tombola(sesion, regalingo)
    if not podio(sesion, regalingo).completo or not ceremonia(sesion, regalingo).completa:
        raise ErrorPartida("La tómbola empieza después del podio y de los trofeos.")
    if regalingo.tombola_empezada:
        raise ErrorPartida("La tómbola ya ha empezado.")
    regalingo.tombola_empezada = True
    sesion.add(regalingo)
    sesion.commit()


def _fila(sesion: Session, regalingo: Regalingo, jugador_id: int) -> Reparto:
    return sesion.exec(
        select(Reparto).where(Reparto.regalingo_id == regalingo.id, Reparto.jugador_id == jugador_id)
    ).one()


def marcar_sacado(sesion: Session, regalingo: Regalingo) -> None:
    """El jugador del turno ha sacado su tanda de premios de la bolsa: pasa al siguiente turno."""
    from app.partida import ErrorPartida

    t = _exigir_tombola(sesion, regalingo)
    if not regalingo.tombola_empezada:
        raise ErrorPartida("Primero empieza la tómbola.")
    actual = t.actual
    if actual is None:
        raise ErrorPartida("Ya se han repartido todos los premios.")
    fila = _fila(sesion, regalingo, actual.jugador_id)
    fila.sacados += actual.tanda
    sesion.add(fila)
    sesion.commit()


def deshacer_sacado(sesion: Session, regalingo: Regalingo) -> None:
    """Deshace la última tanda marcada como sacada (por si se pulsó sin querer)."""
    from app.partida import ErrorPartida

    t = _exigir_tombola(sesion, regalingo)
    ultimo = t.ultimo_sacado()
    if ultimo is None:
        raise ErrorPartida("Aún no se ha sacado ningún premio.")
    fila = _fila(sesion, regalingo, ultimo.jugador_id)
    fila.sacados -= ultimo.ultima_tanda
    sesion.add(fila)
    sesion.commit()
