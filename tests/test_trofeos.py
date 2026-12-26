"""Catálogo y reparto de trofeos (sin base de datos)."""

import random
from collections import Counter
from datetime import datetime, timedelta

import pytest

from app.trofeos import (
    CATALOGO,
    MAX_TROFEOS,
    TIPOS,
    Datos,
    JugadorDatos,
    RegaloDatos,
    TipoTrofeo,
    VotoDatos,
    orden_de_entrega,
    repartir,
)

T0 = datetime(2026, 12, 24, 20, 0)
NOMBRES = ["Ana", "Bea", "Carlos", "Dani", "Eva", "Fran", "Gema", "Hugo", "Iris", "Juan", "Lola", "Mario"]


def partida(votos: dict[str, dict[int, str | None]], n: int | None = None, **opciones) -> Datos:
    """Jugadores Ana, Bea…; el regalo n.º k es del k-ésimo jugador (salvo que `duenos` diga otra cosa).

    `votos` = {votante: {número de regalo: nombre votado o None para «Es el mío»}}.
    """
    n = n or len(votos)
    nombres = NOMBRES[:n]
    ids = {nombre: i for i, nombre in enumerate(nombres, start=1)}
    papel = set(opciones.get("papel", ()))
    cambios = opciones.get("cambios", {})
    sin_foto = set(opciones.get("sin_foto", ()))
    anadidos = set(opciones.get("anadidos", ()))
    jugadores = [
        JugadorDatos(ids[x], x, x not in papel, T0 + timedelta(minutes=i), cambios.get(x, 0))
        for i, x in enumerate(nombres)
    ]
    regalos = [
        RegaloDatos(100 + k, k, ids[x], k not in sin_foto, x in anadidos)
        for k, x in enumerate(nombres, start=1)
    ]
    minutos = opciones.get("minutos", {})
    lista = [
        VotoDatos(
            ids[votante],
            100 + numero,
            None if votado is None else ids[votado],
            T0 + timedelta(minutes=minutos.get(votante, 30)),
            votante in papel,
        )
        for votante, sus in votos.items()
        for numero, votado in sus.items()
    ]
    return Datos(jugadores, regalos, lista)


def ganadores(datos: Datos, clave: str) -> set[str]:
    puntos = TIPOS[clave].criterio(datos)
    if not puntos:
        return set()
    mejor = max(p for p, _ in puntos.values())
    return {datos.nombre(j) for j, (p, _) in puntos.items() if p == mejor}


def todos_aciertan(n: int) -> dict[str, dict[int, str]]:
    nombres = NOMBRES[:n]
    return {v: {k: x for k, x in enumerate(nombres, start=1) if x != v} for v in nombres}


# --- Criterios ---


def test_ojo_de_halcon_y_complice_perfecto():
    votos = todos_aciertan(4)
    # El regalo 1 (de Ana) solo lo acierta Bea: Carlos y Dani se cruzan.
    votos["Carlos"] |= {1: "Dani", 4: "Ana"}
    votos["Dani"] |= {1: "Carlos", 3: "Ana"}
    d = partida(votos)
    assert ganadores(d, "ojo_de_halcon") == {"Bea"}
    assert ganadores(d, "complice_perfecto") == {"Ana"}
    _, detalle = TIPOS["ojo_de_halcon"].criterio(d)[2]
    assert detalle == "Nadie más acertó el regalo 1"


def test_maestro_del_disfraz_y_libro_abierto():
    votos = todos_aciertan(3)
    votos["Bea"] |= {1: "Carlos", 3: "Ana"}
    votos["Carlos"] |= {1: "Bea", 2: "Ana"}
    d = partida(votos)
    assert ganadores(d, "maestro_del_disfraz") == {"Ana"}  # nadie acierta el regalo 1
    assert ganadores(partida(todos_aciertan(3)), "libro_abierto") == {"Ana", "Bea", "Carlos"}


def test_pleno_francotirador_y_rachas():
    votos = todos_aciertan(4)
    votos["Dani"] = {1: "Bea", 2: "Ana", 3: "Carlos"}
    d = partida(votos)
    assert ganadores(d, "pleno") == {"Ana", "Bea", "Carlos"}
    assert "Dani" not in TIPOS["pleno"].criterio(d)
    assert ganadores(d, "francotirador") == {"Ana", "Bea", "Carlos"}
    assert TIPOS["en_racha"].criterio(d)[1] == (3, "3 aciertos seguidos")


def test_aciertos_del_primero_el_ultimo_y_sin_foto():
    votos = todos_aciertan(3)
    votos["Carlos"] = {1: "Bea", 2: "Ana"}
    d = partida(votos, sin_foto=[2])
    assert ganadores(d, "buen_pie") == {"Bea"}
    assert ganadores(d, "final_feliz") == {"Ana", "Bea"}
    assert ganadores(d, "rayos_x") == {"Ana"}  # Carlos falla el 2, el único sin foto
    assert TIPOS["rayos_x"].criterio(partida(todos_aciertan(3), sin_foto=[2, 3]))[1][1] == (
        "Acertó sin ver la foto los regalos 2 y 3"
    )


def test_mente_colmena_y_espiritu_libre():
    votos = {
        "Ana": {2: "Carlos", 3: "Dani", 4: "Bea"},
        "Bea": {1: "Carlos", 3: "Dani", 4: "Ana"},
        "Carlos": {1: "Dani", 2: "Ana", 4: "Bea"},
        "Dani": {1: "Carlos", 2: "Ana", 3: "Bea"},
    }
    d = partida(votos)
    # Mayorías: regalo 1 → Carlos (2), 2 → Ana (2), 3 → Dani (2), 4 → Bea (2).
    assert ganadores(d, "mente_colmena") == {"Ana", "Bea", "Carlos", "Dani"}
    assert ganadores(d, "espiritu_libre") == {"Ana", "Bea", "Carlos", "Dani"}
    votos["Ana"] = {2: "Bea", 3: "Carlos", 4: "Dani"}
    assert ganadores(partida(votos), "espiritu_libre") == {"Ana"}


def test_lio_de_gemelos():
    votos = todos_aciertan(4)
    votos["Ana"] = {2: "Carlos", 3: "Bea", 4: "Dani"}  # confunde a Bea con Carlos
    d = partida(votos)
    assert ganadores(d, "lio_de_gemelos") == {"Ana"}
    assert TIPOS["lio_de_gemelos"].criterio(d)[1][1] == "Confundió a Bea y Carlos"


def test_narciso_y_veleta():
    votos = todos_aciertan(3)
    votos["Bea"] = {1: None, 3: "Ana"}
    d = partida(votos, cambios={"Carlos": 4, "Ana": 1})
    assert ganadores(d, "narciso") == {"Bea"}
    assert ganadores(d, "veleta") == {"Carlos"}
    assert TIPOS["veleta"].criterio(d)[1][1] == "Cambió 1 voto"


def test_parejas():
    votos = {
        "Ana": {2: "Bea", 3: "Carlos", 4: "Dani"},
        "Bea": {1: "Ana", 3: "Carlos", 4: "Dani"},
        "Carlos": {1: "Dani", 2: "Ana", 4: "Bea"},
        "Dani": {1: "Bea", 2: "Carlos", 3: "Ana"},
    }
    d = partida(votos)
    assert ganadores(d, "almas_gemelas") == {"Ana", "Bea"}
    assert ganadores(d, "pensamos_igual") == {"Ana", "Bea"}  # coinciden en el 3 y el 4
    assert ganadores(d, "polos_opuestos") >= {"Carlos", "Dani"}


def test_trofeos_de_su_propio_regalo():
    votos = {
        "Ana": {2: "Carlos", 3: "Dani", 4: "Bea"},
        "Bea": {1: "Carlos", 3: "Ana", 4: "Dani"},
        "Carlos": {1: "Dani", 2: "Ana", 4: "Bea"},
        "Dani": {1: "Carlos", 2: "Bea", 3: "Ana"},
    }
    d = partida(votos, anadidos=["Bea"])
    # Regalo 1 (de Ana): Carlos, Carlos, Dani → doble de Carlos y pista falsa con 2 nombres.
    assert "Ana" in ganadores(d, "doble")
    assert TIPOS["doble"].criterio(d)[1][1].startswith("Doble de Carlos")
    assert "Ana" in ganadores(d, "pista_falsa")
    assert ganadores(d, "reportero") == {"Bea"}


def test_lo_que_pensaron_los_demas():
    votos = {  # faltan votos: si no, todo el mundo recibe los mismos
        "Ana": {2: "Carlos", 3: "Dani", 4: "Bea"},
        "Bea": {1: "Carlos"},
        "Carlos": {1: "Ana"},
        "Dani": {1: "Carlos", 2: "Bea"},
    }
    d = partida(votos)
    assert ganadores(d, "sospechoso_habitual") == {"Carlos"}  # 3 regalos que no eran suyos
    assert ganadores(d, "iman_de_miradas") == {"Carlos"}
    assert ganadores(d, "agente_secreto") == {"Ana", "Dani"}  # 1 voto cada una


def test_la_partida_solo_cuenta_moviles_que_votan_solos():
    votos = todos_aciertan(4)
    d = partida(votos, papel=["Ana"], minutos={"Ana": 1, "Bea": 5, "Carlos": 9, "Dani": 7})
    assert ganadores(d, "rayo_veloz") == {"Bea"}  # Ana vota en papel
    assert ganadores(d, "sin_prisa") == {"Carlos"}
    assert ganadores(d, "madrugador") == {"Bea"}
    assert ganadores(d, "llegada_triunfal") == {"Dani"}
    votos["Carlos"].pop(1)  # sin terminar de votar
    assert "Carlos" not in ganadores(partida(votos, minutos={"Carlos": 9}), "sin_prisa")


def test_votar_tu_propio_regalo_no_cuenta_para_nada():
    """Todos saben cuál es su regalo: ni «Es el mío» ni un nombre para despistar cuentan."""
    sin = todos_aciertan(4)
    sin["Ana"] = {3: "Carlos", 4: "Dani"}
    con = {v: dict(sus) for v, sus in sin.items()}
    con["Ana"][1] = "Bea"  # Ana despista en su propio regalo (el n.º 1)
    for v, k in (("Bea", 2), ("Carlos", 3), ("Dani", 4)):
        con[v][k] = None  # «Es el mío» en su propio regalo
    d_sin, d_con = partida(sin), partida(con)
    for tipo in CATALOGO:
        assert tipo.criterio(d_con) == tipo.criterio(d_sin), tipo.clave


def test_los_comodines_puntuan_a_todos():
    d = partida(todos_aciertan(5))
    for tipo in CATALOGO:
        if tipo.comodin:
            assert set(tipo.criterio(d)) == set(d.jugadores)


def test_catalogo_bien_formado():
    claves = [t.clave for t in CATALOGO]
    assert len(claves) == len(set(claves))
    assert sum(t.comodin for t in CATALOGO) >= 3
    assert all(t.emoji and t.titulo and t.descripcion for t in CATALOGO)


# --- Reparto ---


def _sencillo(clave: str, puntos: dict[int, float], comodin: bool = False) -> TipoTrofeo:
    return TipoTrofeo(clave, "🏆", clave, clave, lambda d: {j: (p, clave) for j, p in puntos.items()}, comodin)


def test_los_empatados_se_llevan_el_trofeo():
    d = partida(todos_aciertan(3))
    reparto = repartir(d, [_sencillo("a", {1: 2, 2: 2, 3: 1})])
    assert {(g.clave, g.jugador_id) for g in reparto} == {("a", 1), ("a", 2)}


def test_quien_tiene_el_maximo_cede_el_trofeo_al_siguiente():
    d = partida(todos_aciertan(3))
    catalogo = [_sencillo(c, {1: 5, 2: 1}) for c in "abcd"]
    reparto = repartir(d, catalogo, maximo=3)
    assert [g.jugador_id for g in reparto] == [1, 1, 1, 2]


def test_si_nadie_cumple_el_criterio_no_se_entrega():
    d = partida(todos_aciertan(3))
    assert repartir(d, [_sencillo("a", {})]) == []


def test_quien_se_queda_sin_trofeo_recibe_un_comodin_distinto_si_se_puede():
    d = partida(todos_aciertan(4))
    catalogo = [
        _sencillo("a", {1: 1}),
        _sencillo("x", {1: 0, 2: 5, 3: 1, 4: 0}, comodin=True),
        _sencillo("y", {1: 0, 2: 0, 3: 5, 4: 1}, comodin=True),
    ]
    reparto = {g.jugador_id: g.clave for g in repartir(d, catalogo) if g.clave != "a"}
    # Bea es la mejor en x y Carlos en y. Dani queda segunda en los dos: se queda con uno de ellos.
    assert reparto[2] == "x"
    assert reparto[3] == "y"
    assert 1 not in reparto
    assert reparto[4] in {"x", "y"}


@pytest.mark.parametrize("n", range(3, 13))
def test_todos_reciben_entre_1_y_3_trofeos(n):
    azar = random.Random(n)
    nombres = NOMBRES[:n]
    for _ in range(40):
        votos: dict[str, dict[int, str | None]] = {}
        for v in nombres:
            otros = [x for x in nombres if x != v]
            azar.shuffle(otros)
            regalos = [k for k, x in enumerate(nombres, start=1) if x != v]
            votos[v] = {k: x for k, x in zip(regalos, otros) if azar.random() < 0.9}
        d = partida(
            votos,
            n=n,
            papel=azar.sample(nombres, azar.randint(0, 2)),
            cambios={x: azar.randint(0, 3) for x in nombres},
            sin_foto=azar.sample(range(1, n + 1), azar.randint(0, n)),
            anadidos=azar.sample(nombres, azar.randint(0, n)),
            minutos={x: azar.randint(1, 60) for x in nombres},
        )
        reparto = repartir(d)
        cuenta = Counter(g.jugador_id for g in reparto)
        assert set(cuenta) == set(d.jugadores)
        assert max(cuenta.values()) <= MAX_TROFEOS
        assert all(g.detalle for g in reparto)
        assert len({(g.clave, g.jugador_id) for g in reparto}) == len(reparto)


def test_orden_de_la_ceremonia():
    d = partida(todos_aciertan(4))
    reparto = repartir(d)
    orden = orden_de_entrega(reparto)
    assert sorted(orden) == sorted({g.clave for g in reparto})
    comodines = [c for c in orden if TIPOS[c].comodin]
    assert orden[: len(comodines)] == comodines
    importancia = [t.clave for t in CATALOGO]
    resto = orden[len(comodines) :]
    assert resto == sorted(resto, key=importancia.index, reverse=True)  # el más importante, al final


def test_un_trofeo_que_comparten_demasiados_no_se_entrega():
    d = partida(todos_aciertan(8))
    assert repartir(d, [_sencillo("a", dict.fromkeys(range(1, 9), 1))]) == []
    assert len(repartir(d, [_sencillo("a", {1: 1, 2: 1})])) == 2


def test_primero_se_reparte_entre_quien_no_tiene():
    d = partida(todos_aciertan(4))
    catalogo = [_sencillo("a", {1: 5, 2: 1}), _sencillo("b", {1: 5, 2: 1}), _sencillo("c", {2: 5, 1: 1})]
    reparto = [(g.clave, g.jugador_id) for g in repartir(d, catalogo)]
    # «c» se entrega en la primera ronda porque Bea no tenía; «b», en la segunda.
    assert reparto == [("a", 1), ("c", 2), ("b", 1)]


def test_la_segunda_ronda_se_para_en_el_objetivo():
    d = partida(todos_aciertan(4))  # objetivo: 4 + 2 = 6 trofeos
    catalogo = [_sencillo(f"t{i}", {1 + i % 4: 1}) for i in range(12)]
    reparto = repartir(d, catalogo)
    assert len({g.clave for g in reparto}) == 6
