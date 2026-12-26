"""Reparto de los premios de la tómbola."""

import random

import pytest
from sqlmodel import Session

from app.bd import crear_motor, migrar
from app.inscripcion import alta_jugador_papel, anadir_regalos_admin, unir_jugador_movil
from app.modelos import Estado
from app.partida import ErrorPartida, actualizar_ajustes, avanzar, crear_regalingo, paso_siguiente, regalos
from app.revelacion import clasificacion, mostrar_siguiente_puesto, podio, revelar
from app.tombola import (
    Premios,
    Tombola,
    Turno,
    deshacer_sacado,
    empezar_tombola,
    marcar_sacado,
    premios_del_podio,
    premios_por_puesto,
    repartir_premios,
    tandas,
    tombola,
)
from app.trofeos import ceremonia, entregar_siguiente_trofeo
from app.votacion import votar

AZAR = random.Random(0)


def sin_empates(n: int) -> dict[int, int]:
    return {j: j for j in range(1, n + 1)}  # el jugador j queda en el puesto j


# --- Podio ---


def test_el_podio_se_reparte_en_proporcion_n_a_1():
    assert premios_por_puesto(38, 5) == [13, 11, 7, 5, 2]
    assert premios_por_puesto(128, 5) == [43, 35, 25, 17, 8]
    assert premios_por_puesto(15, 5) == [5, 4, 3, 2, 1]
    assert premios_por_puesto(3, 5) == [2, 1, 0, 0, 0]  # 1, 0, 0, 0, 0 y lo que sobra, para los primeros
    assert premios_por_puesto(0, 3) == [0, 0, 0]


def test_los_empatados_suman_sus_puestos_y_se_los_reparten():
    # 15 premios, podio de 5 → 5, 4, 3, 2, 1. Empate en el 1.º: (5 + 4) / 2 = 4,5 → 5 y 4 al azar.
    puestos = {1: 1, 2: 1, 3: 3, 4: 4, 5: 5}
    reparto = premios_del_podio(15, puestos, 5, random.Random(1))
    assert sorted([reparto[1], reparto[2]]) == [4, 5]
    assert (reparto[3], reparto[4], reparto[5]) == (3, 2, 1)
    # Empate en el último puesto del podio que se sale de él: solo cuenta el puesto que cabe.
    puestos = {1: 1, 2: 2, 3: 3, 4: 3}
    reparto = premios_del_podio(6, puestos, 3, AZAR)
    assert reparto[1] == 3 and reparto[2] == 2 and sorted([reparto[3], reparto[4]]) == [0, 1]


def test_si_hay_menos_jugadores_que_puestos_el_podio_se_ajusta():
    assert premios_del_podio(6, sin_empates(3), 5, AZAR) == {1: 3, 2: 2, 3: 1}


# --- Reglas del reparto ---


def test_ejemplos_del_plan():
    # 10 jugadores, podio de 5, 12 trofeos (2 jugadores con 2) y 50 premios.
    trofeos = dict.fromkeys(range(1, 11), 1) | {1: 2, 6: 2}
    reparto = repartir_premios(50, sin_empates(10), 5, trofeos, 60, AZAR)
    assert [reparto[j].podio for j in range(1, 6)] == [13, 11, 7, 5, 2]
    assert reparto[1].trofeos == 2 and reparto[2].trofeos == 1
    assert sum(p.total for p in reparto.values()) == 50
    # Con 200: 6 por trofeo y podio 43, 35, 25, 17, 8.
    reparto = repartir_premios(200, sin_empates(10), 5, trofeos, 60, AZAR)
    assert [reparto[j].podio for j in range(1, 6)] == [43, 35, 25, 17, 8]
    assert reparto[1].trofeos == 12 and reparto[10].trofeos == 6
    assert sum(p.total for p in reparto.values()) == 200


def test_sin_premios_no_hay_reparto():
    reparto = repartir_premios(0, sin_empates(4), 3, dict.fromkeys(range(1, 5), 1), 60, AZAR)
    assert all(p == Premios() for p in reparto.values())


def test_si_no_hay_premios_para_todos_van_al_podio():
    reparto = repartir_premios(5, sin_empates(8), 5, dict.fromkeys(range(1, 9), 1), 60, AZAR)
    assert all(p.trofeos == 0 for p in reparto.values())
    assert [reparto[j].podio for j in range(1, 6)] == [2, 2, 1, 0, 0]


def test_si_hay_para_todos_pero_no_para_todos_los_trofeos_uno_por_jugador():
    trofeos = dict.fromkeys(range(1, 5), 3)  # 4 jugadores, 12 trofeos
    reparto = repartir_premios(6, sin_empates(4), 2, trofeos, 60, AZAR)
    assert all(p.trofeos == 1 for p in reparto.values())
    assert (reparto[1].podio, reparto[2].podio) == (2, 0)  # 2 premios en proporción 2:1


def test_al_menos_un_premio_por_trofeo_aunque_el_porcentaje_no_llegue():
    reparto = repartir_premios(10, sin_empates(4), 2, dict.fromkeys(range(1, 5), 2), 90, AZAR)
    assert all(p.trofeos == 2 for p in reparto.values())  # 8 trofeos → 8 premios
    assert reparto[1].podio + reparto[2].podio == 2


def test_lo_que_sobra_de_los_trofeos_vuelve_al_podio():
    # 20 premios, 40 % = 8 para 3 trofeos → 2 cada uno (6) y sobran 2 → podio 12 + 2 = 14.
    reparto = repartir_premios(20, sin_empates(3), 3, dict.fromkeys(range(1, 4), 1), 60, AZAR)
    assert sum(p.podio for p in reparto.values()) == 14
    assert all(p.trofeos == 2 for p in reparto.values())


@pytest.mark.parametrize("n_jugadores", [3, 5, 8, 12])
def test_se_reparten_todos_y_todos_reciben_algo(n_jugadores):
    azar = random.Random(n_jugadores)
    for _ in range(200):
        n_premios = azar.randint(0, 150)
        top_n = azar.randint(1, 6)
        puestos, puesto = {}, 1
        for j in range(1, n_jugadores + 1):  # empates al azar
            if j > 1 and azar.random() > 0.3:
                puesto = j
            puestos[j] = puesto
        trofeos = {j: azar.randint(1, 3) for j in puestos}
        pct = azar.choice([0, 50, 60, 100])
        reparto = repartir_premios(n_premios, puestos, top_n, trofeos, pct, azar)
        assert sum(p.total for p in reparto.values()) == n_premios
        if n_premios >= n_jugadores:
            assert all(p.total >= 1 for p in reparto.values())
        # Quien queda mejor no recibe menos premios del podio que quien queda peor.
        for a in puestos:
            for b in puestos:
                if puestos[a] < puestos[b]:
                    assert reparto[a].podio >= reparto[b].podio


# --- Partida ---


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    migrar(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


def preparar(sesion, ajustes, n_premios=20):
    """4 jugadores; todos aciertan todo menos Dani, que no vota. Revelado y en premios."""
    r = crear_regalingo(sesion, "Navidad", n_premios=n_premios)
    js = [unir_jugador_movil(sesion, r, n) for n in ("Ana", "Bea", "Carlos")]
    js.append(alta_jugador_papel(sesion, r, "Dani"))
    anadir_regalos_admin(sesion, r, [], 4, ajustes.carpeta_fotos, 20)
    avanzar(sesion, r)
    duenos = dict(zip([g.id for g in regalos(sesion, r)], js, strict=True))
    for j in js[:3]:
        for g in regalos(sesion, r):
            if duenos[g.id].id != j.id:
                votar(sesion, r, j, g, str(duenos[g.id].id))
    avanzar(sesion, r, forzar=True)
    for g in regalos(sesion, r):
        revelar(sesion, r, g.id, duenos[g.id].id)
    avanzar(sesion, r)
    assert r.estado == Estado.PREMIOS
    return r, js


def terminar_ceremonia(sesion, r):
    while not podio(sesion, r).completo:
        mostrar_siguiente_puesto(sesion, r)
    while not ceremonia(sesion, r).completa:
        entregar_siguiente_trofeo(sesion, r)


def test_al_entrar_en_premios_se_calcula_el_reparto(sesion, ajustes):
    r, js = preparar(sesion, ajustes)
    t = tombola(sesion, r)
    assert t.total_premios == 20
    assert all(turno.total >= 1 for turno in t.turnos)
    puestos = {f.jugador_id: f.puesto for f in clasificacion(sesion, r)}
    assert [puestos[turno.jugador_id] for turno in t.turnos] == sorted(puestos.values())  # por clasificación


def test_sin_premios_no_hay_tombola(sesion, ajustes):
    r, _ = preparar(sesion, ajustes, n_premios=0)
    assert tombola(sesion, r) is None


def test_rondas_de_la_tombola():
    """En cada ronda, cada uno al que le quedan premios saca uno, por orden de clasificación."""
    t = Tombola([Turno(1, "Ana", 2, 1, 0, 1), Turno(2, "Bea", 1, 1, 0, 2), Turno(3, "Carlos", 0, 1, 0, 3)])
    assert [x.nombre for _, x in t.cola()] == ["Ana", "Bea", "Carlos", "Ana", "Bea", "Ana"]
    assert (t.ronda_actual, t.n_rondas, t.quedan) == (1, 3, 6)
    assert [x.nombre for x in t.en_esta_ronda()] == ["Bea", "Carlos"]
    assert [x.nombre for x in t.siguiente_ronda()] == ["Ana", "Bea"]
    assert t.antes_que(3) == 2 and t.antes_que(1) == 0
    assert t.ultimo_sacado() is None
    # Ana y Bea ya han sacado el de la primera ronda: le toca a Carlos.
    t = Tombola([Turno(1, "Ana", 2, 1, 1, 1), Turno(2, "Bea", 1, 1, 1, 2), Turno(3, "Carlos", 0, 1, 0, 3)])
    assert t.actual.nombre == "Carlos" and t.ultimo_sacado().nombre == "Bea"
    assert t.siguiente_ronda() == [t.turnos[0], t.turnos[1]]


@pytest.mark.parametrize(
    "premios, esperado",
    [(0, []), (1, [1]), (2, [1, 1]), (3, [1, 1, 1]), (4, [2, 1, 1]), (10, [4, 3, 3]), (12, [4, 4, 4]), (13, [5, 4, 4])],
)
def test_los_premios_se_sacan_en_3_tandas_como_mucho(premios, esperado):
    assert tandas(premios) == esperado


def test_rondas_por_tandas():
    """Con 12 premios, su nombre sale 3 veces y saca 4 cada vez."""
    t = Tombola([Turno(1, "Ana", 9, 3, 0, 1), Turno(2, "Bea", 3, 1, 0, 2), Turno(3, "Carlos", 0, 1, 0, 3)])
    assert [x.nombre for _, x in t.cola()] == ["Ana", "Bea", "Carlos", "Ana", "Bea", "Ana", "Bea"]
    assert [x.tandas for x in t.turnos] == [[4, 4, 4], [2, 1, 1], [1]]
    assert (t.n_rondas, t.quedan) == (3, 17)
    # Ana ha sacado su primera tanda (4): ahora Bea, y deshacer quitaría los 4 de Ana.
    t = Tombola([Turno(1, "Ana", 9, 3, 4, 1), Turno(2, "Bea", 3, 1, 0, 2), Turno(3, "Carlos", 0, 1, 0, 3)])
    assert t.actual.nombre == "Bea" and t.actual.tanda == 2
    assert t.ultimo_sacado().nombre == "Ana" and t.ultimo_sacado().ultima_tanda == 4


def test_una_tombola_a_medias_de_antes_de_las_tandas_sigue_bien():
    """Si se actualiza la app con la tómbola empezada uno a uno, se completa la tanda a medias."""
    ana = Turno(1, "Ana", 9, 3, 2, 1)  # 12 premios = 4 + 4 + 4, llevaba 2
    assert (ana.tandas_sacadas, ana.tandas_empezadas, ana.tanda, ana.ultima_tanda) == (0, 1, 2, 2)
    t = Tombola([ana])
    assert t.actual.nombre == "Ana" and t.ronda_actual == 1 and t.ultimo_sacado().nombre == "Ana"


def test_turnos_de_la_tombola(sesion, ajustes):
    r, js = preparar(sesion, ajustes)
    with pytest.raises(ErrorPartida, match="después del podio"):
        empezar_tombola(sesion, r)
    terminar_ceremonia(sesion, r)
    with pytest.raises(ErrorPartida, match="Primero empieza"):
        marcar_sacado(sesion, r)
    with pytest.raises(ErrorPartida, match="ningún premio"):
        deshacer_sacado(sesion, r)
    empezar_tombola(sesion, r)
    t = tombola(sesion, r)
    primero, segundo = t.turnos[0], t.turnos[1]
    assert t.actual.jugador_id == primero.jugador_id and t.antes_que(segundo.jugador_id) == 1
    assert any("tómbola" in a for a in paso_siguiente(sesion, r).avisos)

    marcar_sacado(sesion, r)  # saca su primera tanda entera
    t = tombola(sesion, r)
    assert t.turnos[0].sacados == primero.tandas[0] and t.actual.jugador_id == segundo.jugador_id
    deshacer_sacado(sesion, r)  # se pulsó sin querer: se deshace la tanda entera
    t = tombola(sesion, r)
    assert t.actual.jugador_id == primero.jugador_id and t.sacados == 0
    n_turnos = sum(x.n_tandas for x in t.turnos)
    assert n_turnos <= 3 * len(t.turnos) and t.n_rondas <= 3
    for _ in range(n_turnos):
        marcar_sacado(sesion, r)
    t = tombola(sesion, r)
    assert t.completa and t.sacados == 20 and all(x.completo for x in t.turnos)
    assert paso_siguiente(sesion, r).avisos == []
    with pytest.raises(ErrorPartida, match="todos los premios"):
        marcar_sacado(sesion, r)


def test_los_ajustes_recalculan_la_tombola_hasta_que_empieza(sesion, ajustes):
    r, _ = preparar(sesion, ajustes)
    actualizar_ajustes(sesion, r, r.nombre, r.top_n, 2, 5, n_premios=40, porcentaje_podio=50)
    assert tombola(sesion, r).total_premios == 40
    terminar_ceremonia(sesion, r)
    empezar_tombola(sesion, r)
    with pytest.raises(ErrorPartida, match="ya ha empezado"):
        actualizar_ajustes(sesion, r, r.nombre, r.top_n, 2, 5, n_premios=10)
    actualizar_ajustes(sesion, r, "Otro nombre", r.top_n, 2, 5)  # el nombre sí se puede cambiar
    assert tombola(sesion, r).total_premios == 40


def test_ajustes_de_la_tombola_validos(sesion):
    r = crear_regalingo(sesion, "Navidad")
    assert r.n_premios == 0 and r.porcentaje_podio == 60
    with pytest.raises(ErrorPartida):
        crear_regalingo(sesion, "Navidad", n_premios=-1)
    with pytest.raises(ErrorPartida):
        actualizar_ajustes(sesion, r, "N", 5, 2, 5, porcentaje_podio=101)
