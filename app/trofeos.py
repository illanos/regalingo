"""Trofeos especiales: catálogo, criterios y reparto.

Cada trofeo tiene un criterio que puntúa a los jugadores (más es mejor) y
explica por qué. Reglas del reparto:

- Se recorren los trofeos por orden de importancia; cada uno se lo lleva el
  mejor (si hay empate, todos los empatados).
- Nadie tiene más de MAX_TROFEOS: si el mejor ya los tiene, pasa al siguiente.
- Si nadie cumple el criterio, el trofeo no se entrega.
- Al final, quien no tenga ninguno recibe el comodín en el que mejor queda.

La primera parte del módulo no sabe nada de la base de datos: recibe los
datos de la partida y calcula. Al final están las funciones que leen y
guardan en la base de datos.
"""

from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from itertools import combinations

MAX_TROFEOS = 3

# --- Datos de la partida ---


@dataclass(frozen=True)
class JugadorDatos:
    id: int
    nombre: str
    movil: bool
    unido_en: datetime
    cambios_voto: int = 0


@dataclass(frozen=True)
class RegaloDatos:
    id: int
    numero: int
    dueno: int
    con_foto: bool
    anadido_por_dueno: bool


@dataclass(frozen=True)
class VotoDatos:
    votante: int
    regalo: int
    votado: int | None  # None si marcó «Es el mío»
    momento: datetime
    por_admin: bool = False


class Datos:
    """La partida ya revelada, con consultas útiles para los criterios."""

    def __init__(self, jugadores: list[JugadorDatos], regalos: list[RegaloDatos], votos: list[VotoDatos]):
        self.jugadores = {j.id: j for j in jugadores}
        self.regalos = sorted(regalos, key=lambda g: g.numero)
        self.regalo = {g.id: g for g in regalos}
        self.regalo_de = {g.dueno: g for g in regalos}
        # Cada uno sabe cuál es su regalo: votarlo no es adivinar, así que esos votos
        # («Es el mío» o un nombre para despistar) no cuentan para ningún trofeo.
        votos = [v for v in votos if v.regalo in self.regalo and self.regalo[v.regalo].dueno != v.votante]
        self.votos = votos
        self.votos_de: dict[int, dict[int, VotoDatos]] = defaultdict(dict)
        self.votos_a: dict[int, list[VotoDatos]] = defaultdict(list)
        for v in votos:
            self.votos_de[v.votante][v.regalo] = v
            self.votos_a[v.regalo].append(v)

    def nombre(self, jugador_id: int) -> str:
        return self.jugadores[jugador_id].nombre

    def acierta(self, v: VotoDatos) -> bool:
        dueno = self.regalo[v.regalo].dueno
        return v.votante != dueno and v.votado == dueno

    def acertantes(self, regalo: RegaloDatos) -> list[int]:
        return [v.votante for v in self.votos_a[regalo.id] if self.acierta(v)]

    def aciertos(self, jugador_id: int) -> list[RegaloDatos]:
        return [self.regalo[g] for g, v in self.votos_de[jugador_id].items() if self.acierta(v)]

    def nombres_votados(self, regalo: RegaloDatos) -> Counter:
        """Cuántas veces se votó a cada jugador para este regalo (sin contar al dueño ni «Es el mío»)."""
        return Counter(
            v.votado for v in self.votos_a[regalo.id] if v.votado is not None and v.votante != regalo.dueno
        )

    def mayoria(self, regalo: RegaloDatos) -> set[int]:
        """Los nombres más votados para el regalo, si al menos dos personas coincidieron."""
        cuenta = self.nombres_votados(regalo)
        if not cuenta:
            return set()
        maximo = max(cuenta.values())
        return {j for j, n in cuenta.items() if n == maximo} if maximo >= 2 else set()

    def regalos_a_votar(self, jugador_id: int) -> list[RegaloDatos]:
        return [g for g in self.regalos if g.dueno != jugador_id]

    def ha_terminado(self, jugador_id: int) -> bool:
        votados = self.votos_de[jugador_id]
        return all(g.id in votados for g in self.regalos_a_votar(jugador_id))


Puntuacion = dict[int, tuple[float, str]]  # id del jugador → (puntuación, por qué)


def _lista(numeros: list[int]) -> str:
    textos = [str(n) for n in sorted(numeros)]
    return textos[0] if len(textos) == 1 else ", ".join(textos[:-1]) + " y " + textos[-1]


def _veces(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


# --- Criterios ---
# Cada criterio devuelve solo a los jugadores que lo cumplen.

# Aciertos


def _ojo_de_halcon(d: Datos) -> Puntuacion:
    unicos: dict[int, list[int]] = defaultdict(list)
    for g in d.regalos:
        acertantes = d.acertantes(g)
        if len(acertantes) == 1:
            unicos[acertantes[0]].append(g.numero)
    return {
        j: (len(nums), f"Nadie más acertó el regalo {_lista(nums)}" if len(nums) == 1
            else f"Nadie más acertó los regalos {_lista(nums)}")
        for j, nums in unicos.items()
    }


def _trebol(d: Datos) -> Puntuacion:
    resultado = {}
    for j in d.jugadores:
        acertados = d.aciertos(j)
        if acertados:
            dificil = min(acertados, key=lambda g: len(d.acertantes(g)))
            k = len(d.acertantes(dificil))
            resultado[j] = (-k, f"Acertó el regalo {dificil.numero}, que solo adivinaron {k}")
    return resultado


def _francotirador(d: Datos) -> Puntuacion:
    return {
        j: (len(a), _veces(len(a), "acierto", "aciertos"))
        for j in d.jugadores
        if (a := d.aciertos(j))
    }


def _pleno(d: Datos) -> Puntuacion:
    return {
        j: (1, "Acertó todos los regalos")
        for j in d.jugadores
        if d.regalos_a_votar(j) and len(d.aciertos(j)) == len(d.regalos_a_votar(j))
    }


def _en_racha(d: Datos) -> Puntuacion:
    resultado = {}
    for j in d.jugadores:
        mejor = actual = 0
        for g in d.regalos_a_votar(j):
            v = d.votos_de[j].get(g.id)
            actual = actual + 1 if v and d.acierta(v) else 0
            mejor = max(mejor, actual)
        if mejor >= 2:
            resultado[j] = (mejor, f"{mejor} aciertos seguidos")
    return resultado


def _acerto_regalo(d: Datos, regalo: RegaloDatos | None, texto: str) -> Puntuacion:
    if regalo is None:
        return {}
    return {v.votante: (1, texto) for v in d.votos_a[regalo.id] if d.acierta(v)}


def _buen_pie(d: Datos) -> Puntuacion:
    primero = d.regalos[0] if d.regalos else None
    return _acerto_regalo(d, primero, "Acertó el regalo n.º 1")


def _final_feliz(d: Datos) -> Puntuacion:
    ultimo = d.regalos[-1] if d.regalos else None
    return _acerto_regalo(d, ultimo, f"Acertó el último regalo (n.º {ultimo.numero})" if ultimo else "")


def _rayos_x(d: Datos) -> Puntuacion:
    resultado = {}
    for j in d.jugadores:
        sin_foto = [g.numero for g in d.aciertos(j) if not g.con_foto]
        if sin_foto:
            que = "el regalo" if len(sin_foto) == 1 else "los regalos"
            resultado[j] = (len(sin_foto), f"Acertó sin ver la foto {que} {_lista(sin_foto)}")
    return resultado


# Forma de votar


def _mente_colmena(d: Datos) -> Puntuacion:
    resultado = {}
    for j, votos in d.votos_de.items():
        n = sum(1 for v in votos.values() if v.votado in d.mayoria(d.regalo[v.regalo]))
        if n:
            resultado[j] = (n, f"Votó {_veces(n, 'vez', 'veces')} lo mismo que la mayoría")
    return resultado


def _votos_unicos(d: Datos, jugador_id: int) -> int:
    n = 0
    for v in d.votos_de[jugador_id].values():
        if v.votado is not None and d.nombres_votados(d.regalo[v.regalo])[v.votado] == 1:
            n += 1
    return n


def _espiritu_libre(d: Datos) -> Puntuacion:
    return {
        j: (n, f"{_veces(n, 'voto', 'votos')} que no coincidieron con nadie")
        for j in d.jugadores
        if (n := _votos_unicos(d, j))
    }


def _lio_de_gemelos(d: Datos) -> Puntuacion:
    resultado = {}
    for j, votos in d.votos_de.items():
        parejas = set()
        for v in votos.values():
            a, b = v.votado, d.regalo[v.regalo].dueno
            if a is None or a == b or a == j or b == j:
                continue
            regalo_de_a = d.regalo_de.get(a)
            otro = votos.get(regalo_de_a.id) if regalo_de_a else None
            if otro and otro.votado == b:
                parejas.add(frozenset((a, b)))
        if parejas:
            nombres = " y ".join(sorted(d.nombre(x) for x in next(iter(parejas))))
            resultado[j] = (len(parejas), f"Confundió a {nombres}")
    return resultado


def _narciso(d: Datos) -> Puntuacion:
    resultado = {}
    for v in d.votos:
        if v.votado is None and d.regalo[v.regalo].dueno != v.votante:
            resultado[v.votante] = (1, f"Dijo que el regalo {d.regalo[v.regalo].numero} era suyo")
    return resultado


def _veleta(d: Datos) -> Puntuacion:
    return {
        j.id: (j.cambios_voto, f"Cambió {_veces(j.cambios_voto, 'voto', 'votos')}")
        for j in d.jugadores.values()
        if j.cambios_voto
    }


# Parejas


def _coincidencias(d: Datos, a: int, b: int) -> tuple[int, int]:
    """(regalos que votaron los dos con un nombre, en cuántos pusieron el mismo)."""
    va, vb = d.votos_de[a], d.votos_de[b]
    comunes = [g for g in va if g in vb and va[g].votado is not None and vb[g].votado is not None]
    return len(comunes), sum(1 for g in comunes if va[g].votado == vb[g].votado)


def _mejor_pareja(d: Datos, valor: Callable[[int, int], float | None], texto: Callable[[str], str]) -> Puntuacion:
    resultado: Puntuacion = {}
    for a, b in combinations(d.jugadores, 2):
        v = valor(a, b)
        if v is None:
            continue
        for yo, otro in ((a, b), (b, a)):
            if yo not in resultado or v > resultado[yo][0]:
                resultado[yo] = (v, texto(d.nombre(otro)))
    return resultado


def _almas_gemelas(d: Datos) -> Puntuacion:
    def valor(a, b):
        ga, gb = d.regalo_de.get(a), d.regalo_de.get(b)
        if not ga or not gb:
            return None
        va, vb = d.votos_de[a].get(gb.id), d.votos_de[b].get(ga.id)
        return 1 if va and vb and d.acierta(va) and d.acierta(vb) else None

    return _mejor_pareja(d, valor, lambda otro: f"Con {otro}: cada uno acertó el regalo del otro")


def _pensamos_igual(d: Datos) -> Puntuacion:
    def valor(a, b):
        _, iguales = _coincidencias(d, a, b)
        return iguales if iguales >= 2 else None

    return _mejor_pareja(d, valor, lambda otro: f"Votó casi igual que {otro}")


def _polos_opuestos(d: Datos) -> Puntuacion:
    def valor(a, b):
        comunes, iguales = _coincidencias(d, a, b)
        return comunes if iguales == 0 and comunes >= 2 else None

    return _mejor_pareja(d, valor, lambda otro: f"No coincidió en nada con {otro}")


# Su propio regalo


def _maestro_del_disfraz(d: Datos) -> Puntuacion:
    return {
        g.dueno: (len(d.votos_a[g.id]), f"Nadie adivinó que el regalo {g.numero} era suyo")
        for g in d.regalos
        if not d.acertantes(g) and d.votos_a[g.id]
    }


def _complice_perfecto(d: Datos) -> Puntuacion:
    return {
        g.dueno: (1, f"Solo {d.nombre(a[0])} adivinó que el regalo {g.numero} era suyo")
        for g in d.regalos
        if len(a := d.acertantes(g)) == 1
    }


def _libro_abierto(d: Datos) -> Puntuacion:
    otros = len(d.jugadores) - 1
    return {
        g.dueno: (1, f"Todos adivinaron que el regalo {g.numero} era suyo")
        for g in d.regalos
        if otros > 0 and len(d.acertantes(g)) == otros
    }


def _pista_falsa(d: Datos) -> Puntuacion:
    resultado = {}
    for g in d.regalos:
        distintos = len([j for j in d.nombres_votados(g) if j != g.dueno])
        if distintos >= 2:
            resultado[g.dueno] = (distintos, f"Su regalo se lo atribuyeron a {distintos} personas distintas")
    return resultado


def _doble(d: Datos) -> Puntuacion:
    resultado = {}
    for g in d.regalos:
        falsos = Counter({j: n for j, n in d.nombres_votados(g).items() if j != g.dueno})
        if not falsos:
            continue
        otro, n = falsos.most_common(1)[0]
        if n >= 2 and n > len(d.acertantes(g)):
            resultado[g.dueno] = (n, f"Doble de {d.nombre(otro)}: {n} personas pensaron que su regalo era de {d.nombre(otro)}")
    return resultado


# Lo que pensaron los demás


def _votos_recibidos(d: Datos, solo_falsos: bool) -> Counter:
    cuenta: Counter = Counter()
    for v in d.votos:
        if v.votado is not None and not (solo_falsos and d.regalo[v.regalo].dueno == v.votado):
            cuenta[v.votado] += 1
    return cuenta


def _sospechoso_habitual(d: Datos) -> Puntuacion:
    return {
        j: (n, f"Le atribuyeron {_veces(n, 'regalo', 'regalos')} que no eran suyos")
        for j, n in _votos_recibidos(d, solo_falsos=True).items()
    }


def _iman_de_miradas(d: Datos) -> Puntuacion:
    return {j: (n, f"Recibió {_veces(n, 'voto', 'votos')}") for j, n in _votos_recibidos(d, solo_falsos=False).items()}


def _agente_secreto(d: Datos) -> Puntuacion:
    cuenta = _votos_recibidos(d, solo_falsos=False)
    return {
        j: (-cuenta[j], "Casi nadie le votó" if cuenta[j] else "Nadie le votó")
        for j in d.jugadores
    }


# La partida


def _fin_de_votacion(d: Datos) -> dict[int, datetime]:
    """Cuándo terminó de votar cada jugador con móvil que votó todo él mismo."""
    resultado = {}
    for j in d.jugadores.values():
        votos = d.votos_de[j.id].values()
        if j.movil and votos and d.ha_terminado(j.id) and not any(v.por_admin for v in votos):
            resultado[j.id] = max(v.momento for v in votos)
    return resultado


def _rayo_veloz(d: Datos) -> Puntuacion:
    return {j: (-t.timestamp(), "Primera persona en terminar de votar") for j, t in _fin_de_votacion(d).items()}


def _sin_prisa(d: Datos) -> Puntuacion:
    return {j: (t.timestamp(), "Última persona en terminar de votar") for j, t in _fin_de_votacion(d).items()}


def _madrugador(d: Datos) -> Puntuacion:
    return {j.id: (-j.unido_en.timestamp(), "Primera persona en unirse") for j in d.jugadores.values() if j.movil}


def _llegada_triunfal(d: Datos) -> Puntuacion:
    return {j.id: (j.unido_en.timestamp(), "Última persona en unirse") for j in d.jugadores.values() if j.movil}


def _reportero(d: Datos) -> Puntuacion:
    return {
        g.dueno: (1, "Subió la foto de su propio regalo")
        for g in d.regalos
        if g.anadido_por_dueno and g.con_foto
    }


# Comodines: todos los jugadores puntúan, para que siempre haya uno que dar.


def _imaginacion(d: Datos) -> Puntuacion:
    resultado = {}
    for j in d.jugadores:
        n = sum(
            1 for v in d.votos_de[j].values()
            if v.votado is not None and v.votado not in d.mayoria(d.regalo[v.regalo])
        )
        resultado[j] = (n, f"{_veces(n, 'voto original', 'votos originales')}")
    return resultado


def _intuicion(d: Datos) -> Puntuacion:
    resultado = {}
    for j in d.jugadores:
        dificiles = [
            g for g in d.aciertos(j) if len(d.acertantes(g)) * 2 < len(d.jugadores) - 1
        ]
        texto = (
            f"Acertó {_veces(len(dificiles), 'regalo', 'regalos')} que la mayoría falló"
            if dificiles else "Siguió su instinto hasta el final"
        )
        resultado[j] = (len(dificiles), texto)
    return resultado


def _corazon_valiente(d: Datos) -> Puntuacion:
    return {j: (-len(d.aciertos(j)), "Lo dio todo hasta el último voto") for j in d.jugadores}


# --- Catálogo ---


@dataclass(frozen=True)
class TipoTrofeo:
    clave: str
    emoji: str
    titulo: str
    descripcion: str
    criterio: Callable[[Datos], Puntuacion]
    comodin: bool = False


# Por orden de importancia: los primeros tienen prioridad si alguien llega al máximo.
# En la ceremonia se entregan al revés (primero los comodines, al final los más difíciles).
CATALOGO: list[TipoTrofeo] = [
    TipoTrofeo("pleno", "💯", "Pleno", "Acertó todos los regalos", _pleno),
    TipoTrofeo("ojo_de_halcon", "🦅", "Ojo de halcón", "Nadie más acertó uno de sus regalos", _ojo_de_halcon),
    TipoTrofeo("maestro_del_disfraz", "🎩", "Maestro del disfraz", "Nadie adivinó que su regalo era suyo", _maestro_del_disfraz),
    TipoTrofeo("francotirador", "🎯", "Francotirador", "Más aciertos", _francotirador),
    TipoTrofeo("trebol", "🍀", "Trébol de cuatro hojas", "Acertó el regalo más difícil", _trebol),
    TipoTrofeo("almas_gemelas", "💞", "Almas gemelas", "Cada uno acertó el regalo del otro", _almas_gemelas),
    TipoTrofeo("complice_perfecto", "🤝", "Cómplice perfecto", "Su regalo lo acertó una sola persona", _complice_perfecto),
    TipoTrofeo("en_racha", "🎰", "En racha", "Más aciertos seguidos", _en_racha),
    TipoTrofeo("doble", "🥸", "Doble de…", "La mayoría pensó que su regalo era de otra persona", _doble),
    TipoTrofeo("mente_colmena", "🧠", "Mente colmena", "Votó más veces lo mismo que la mayoría", _mente_colmena),
    TipoTrofeo("espiritu_libre", "🦄", "Espíritu libre", "Más votos que no coincidieron con nadie", _espiritu_libre),
    TipoTrofeo("lio_de_gemelos", "🔀", "Lío de gemelos", "Confundió a dos personas entre sí", _lio_de_gemelos),
    TipoTrofeo("pista_falsa", "🕶️", "Pista falsa", "A su regalo le atribuyeron más nombres distintos", _pista_falsa),
    TipoTrofeo("sospechoso_habitual", "🎭", "Sospechoso habitual", "Le atribuyeron más regalos que no eran suyos", _sospechoso_habitual),
    TipoTrofeo("pensamos_igual", "👯", "Pensamos igual", "Los dos con los votos más parecidos", _pensamos_igual),
    TipoTrofeo("polos_opuestos", "🙃", "Polos opuestos", "Los dos con los votos más distintos", _polos_opuestos),
    TipoTrofeo("libro_abierto", "📖", "Libro abierto", "Su regalo lo acertaron todos", _libro_abierto),
    TipoTrofeo("rayos_x", "📦", "Visión de rayos X", "Acertó un regalo sin foto", _rayos_x),
    TipoTrofeo("buen_pie", "🌅", "Empezó con buen pie", "Acertó el regalo n.º 1", _buen_pie),
    TipoTrofeo("final_feliz", "🎬", "Final feliz", "Acertó el último regalo", _final_feliz),
    TipoTrofeo("narciso", "🪞", "Narciso", "Dijo que era suyo un regalo que no lo era", _narciso),
    TipoTrofeo("iman_de_miradas", "🧲", "Imán de miradas", "Recibió más votos", _iman_de_miradas),
    TipoTrofeo("veleta", "🔄", "Veleta", "Cambió más veces sus votos", _veleta),
    TipoTrofeo("rayo_veloz", "⚡", "Rayo veloz", "Terminó de votar antes que nadie", _rayo_veloz),
    TipoTrofeo("sin_prisa", "🐢", "Sin prisa pero sin pausa", "Se tomó su tiempo para votar", _sin_prisa),
    TipoTrofeo("reportero", "📸", "Reportero", "Subió la foto de su propio regalo", _reportero),
    TipoTrofeo("agente_secreto", "👻", "Agente secreto", "Casi nadie le votó", _agente_secreto),
    TipoTrofeo("madrugador", "🐣", "Madrugador", "Se unió antes que nadie", _madrugador),
    TipoTrofeo("llegada_triunfal", "🦉", "Llegada triunfal", "Se unió la última persona", _llegada_triunfal),
    TipoTrofeo("imaginacion", "🌈", "Imaginación desbordante", "Los votos más originales", _imaginacion, comodin=True),
    TipoTrofeo("intuicion", "🎲", "Intuición salvaje", "Acertó donde la mayoría falló", _intuicion, comodin=True),
    TipoTrofeo("corazon_valiente", "💪", "Corazón valiente", "Lo dio todo", _corazon_valiente, comodin=True),
]
TIPOS = {t.clave: t for t in CATALOGO}


@dataclass(frozen=True)
class TrofeoGanado:
    clave: str
    jugador_id: int
    detalle: str


def objetivo_de_trofeos(n_jugadores: int) -> int:
    """Cuántos trofeos se intentan entregar en total: uno por jugador y la mitad más de extra."""
    return n_jugadores + n_jugadores // 2


def max_empatados(n_jugadores: int) -> int:
    """Un trofeo que comparten más personas que esto no es especial y no se entrega."""
    return max(2, n_jugadores // 4)


def repartir(datos: Datos, catalogo: list[TipoTrofeo] = CATALOGO, maximo: int = MAX_TROFEOS) -> list[TrofeoGanado]:
    """Reparte los trofeos. Todo el mundo se lleva al menos uno y nadie más de `maximo`.

    1. Primera ronda, por orden de importancia: cada trofeo se entrega solo si
       alguno de sus ganadores aún no tiene ninguno (para repartir entre más gente).
    2. Segunda ronda: los que quedan, por orden de importancia, hasta llegar
       a objetivo_de_trofeos().
    3. Comodines para quien siga sin trofeo.
    """
    n = len(datos.jugadores)
    ganados: list[TrofeoGanado] = []
    cuenta: Counter = Counter()
    puntos = {t.clave: t.criterio(datos) for t in catalogo if not t.comodin}

    def ganadores(tipo: TipoTrofeo) -> list[int]:
        """Los mejores con hueco; si los mejores están llenos, los siguientes."""
        candidatos = dict(puntos[tipo.clave])
        while candidatos:
            mejor = max(p for p, _ in candidatos.values())
            grupo = [j for j, (p, _) in candidatos.items() if p == mejor]
            if len(grupo) > max_empatados(n):
                return []
            libres = sorted(j for j in grupo if cuenta[j] < maximo)
            if libres:
                return libres
            for j in grupo:
                del candidatos[j]
        return []

    def entregar(tipo: TipoTrofeo, jugadores: list[int]) -> None:
        for j in jugadores:
            ganados.append(TrofeoGanado(tipo.clave, j, puntos[tipo.clave][j][1]))
            cuenta[j] += 1

    pendientes = [t for t in catalogo if not t.comodin]
    for tipo in list(pendientes):
        grupo = ganadores(tipo)
        if grupo and any(cuenta[j] == 0 for j in grupo):
            entregar(tipo, grupo)
            pendientes.remove(tipo)
    entregados = len({g.clave for g in ganados})
    for tipo in pendientes:
        if entregados >= objetivo_de_trofeos(n):
            break
        if grupo := ganadores(tipo):
            entregar(tipo, grupo)
            entregados += 1

    # Comodines: a cada jugador sin trofeo, el comodín en el que mejor queda entre los que siguen sin trofeo.
    sin_trofeo = [j for j in datos.jugadores if cuenta[j] == 0]
    comodines = [t for t in catalogo if t.comodin]
    if sin_trofeo and comodines:
        puntos_comodin = {t.clave: t.criterio(datos) for t in comodines}
        usados: Counter = Counter()
        for j in sorted(sin_trofeo):

            def posicion(tipo: TipoTrofeo, j=j) -> tuple[int, int, int]:
                puntos = puntos_comodin[tipo.clave]
                mio = puntos[j][0]
                por_delante = sum(1 for k in sin_trofeo if puntos[k][0] > mio)
                return (por_delante, usados[tipo.clave], comodines.index(tipo))

            elegido = min(comodines, key=posicion)
            usados[elegido.clave] += 1
            ganados.append(TrofeoGanado(elegido.clave, j, puntos_comodin[elegido.clave][j][1]))
    return ganados


def orden_de_entrega(ganados: list[TrofeoGanado], catalogo: list[TipoTrofeo] = CATALOGO) -> list[str]:
    """Claves de los trofeos entregados, en el orden de la ceremonia."""
    entregados = {g.clave for g in ganados}
    comodines = [t.clave for t in catalogo if t.comodin and t.clave in entregados]
    resto = [t.clave for t in reversed(catalogo) if not t.comodin and t.clave in entregados]
    return comodines + resto


# --- Base de datos ---

from sqlmodel import Session, delete, select  # noqa: E402

from app.modelos import Estado, Jugador, Regalingo, Regalo, SubidoPor, TipoJugador, Voto  # noqa: E402
from app.modelos import Trofeo as TrofeoBD  # noqa: E402


def datos_de_la_partida(sesion: Session, regalingo: Regalingo) -> Datos:
    lista_jugadores = sesion.exec(select(Jugador).where(Jugador.regalingo_id == regalingo.id)).all()
    lista_regalos = sesion.exec(select(Regalo).where(Regalo.regalingo_id == regalingo.id)).all()
    lista_votos = sesion.exec(select(Voto).where(Voto.regalingo_id == regalingo.id)).all()
    return Datos(
        [
            JugadorDatos(j.id, j.nombre, j.tipo == TipoJugador.MOVIL, j.unido_en, j.cambios_voto)
            for j in lista_jugadores
        ],
        [
            RegaloDatos(
                g.id, g.numero, g.propietario_id, g.foto is not None, g.subido_por == SubidoPor.JUGADOR
            )
            for g in lista_regalos
            if g.propietario_id is not None and g.numero is not None
        ],
        [
            VotoDatos(v.votante_id, v.regalo_id, v.votado_id, v.actualizado_en, v.introducido_por_admin)
            for v in lista_votos
        ],
    )


def calcular_trofeos(sesion: Session, regalingo: Regalingo) -> None:
    """Reparte los trofeos y los guarda (sin hacer commit). Sustituye los que hubiera."""
    sesion.exec(delete(TrofeoBD).where(TrofeoBD.regalingo_id == regalingo.id))
    ganados = repartir(datos_de_la_partida(sesion, regalingo))
    orden = {clave: i for i, clave in enumerate(orden_de_entrega(ganados), start=1)}
    for g in ganados:
        sesion.add(
            TrofeoBD(
                regalingo_id=regalingo.id,
                clave=g.clave,
                jugador_id=g.jugador_id,
                detalle=g.detalle,
                orden=orden[g.clave],
            )
        )
    regalingo.trofeos_revelados = 0
    sesion.add(regalingo)


@dataclass
class Ganador:
    jugador_id: int
    nombre: str
    detalle: str


@dataclass
class Entrega:
    """Un paso de la ceremonia: un trofeo y quien lo gana (pueden ser varios si empatan)."""

    orden: int
    tipo: TipoTrofeo
    ganadores: list[Ganador]


@dataclass
class Ceremonia:
    entregas: list[Entrega]
    reveladas: int

    @property
    def completa(self) -> bool:
        return self.reveladas >= len(self.entregas)

    @property
    def siguiente(self) -> Entrega | None:
        return None if self.completa else self.entregas[self.reveladas]

    @property
    def ultima(self) -> Entrega | None:
        return self.entregas[self.reveladas - 1] if self.reveladas else None

    def visibles(self) -> list[Entrega]:
        return self.entregas[: self.reveladas]

    def de_jugador(self, jugador_id: int) -> list[tuple[TipoTrofeo, str]]:
        """Los trofeos ya entregados a un jugador, con el motivo."""
        return [
            (e.tipo, g.detalle)
            for e in self.visibles()
            for g in e.ganadores
            if g.jugador_id == jugador_id
        ]


def ceremonia(sesion: Session, regalingo: Regalingo) -> Ceremonia:
    nombres = {
        j.id: j.nombre
        for j in sesion.exec(select(Jugador).where(Jugador.regalingo_id == regalingo.id))
    }
    filas = sesion.exec(
        select(TrofeoBD).where(TrofeoBD.regalingo_id == regalingo.id).order_by(TrofeoBD.orden, TrofeoBD.id)
    ).all()
    entregas: dict[int, Entrega] = {}
    for t in filas:
        tipo = TIPOS.get(t.clave)
        if tipo is None:  # un trofeo que ya no está en el catálogo
            continue
        entrega = entregas.setdefault(t.orden, Entrega(t.orden, tipo, []))
        entrega.ganadores.append(Ganador(t.jugador_id, nombres.get(t.jugador_id, "?"), t.detalle))
    lista = list(entregas.values())
    reveladas = len(lista) if regalingo.estado == Estado.FINALIZADO else min(regalingo.trofeos_revelados, len(lista))
    return Ceremonia(lista, reveladas)


def entregar_siguiente_trofeo(sesion: Session, regalingo: Regalingo) -> None:
    from app.partida import ErrorPartida
    from app.revelacion import podio

    if regalingo.estado != Estado.PREMIOS:
        raise ErrorPartida("No estamos en la entrega de premios.")
    if not podio(sesion, regalingo).completo:
        raise ErrorPartida("Primero termina de mostrar el podio.")
    if ceremonia(sesion, regalingo).completa:
        raise ErrorPartida("Ya se han entregado todos los trofeos.")
    regalingo.trofeos_revelados += 1
    sesion.add(regalingo)
    sesion.commit()
