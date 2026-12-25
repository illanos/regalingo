"""Tests de las reglas de puntuación (sin base de datos)."""

from app.puntuacion import PuntosRegalo, clasificar, puntuar_regalo

# 5 jugadores: 1 es el dueño; votan 2, 3, 4 y 5. Valores por defecto: 2 por acierto, 5 máximo.


def puntuar(votos, n=5, acierto=2, maximo=5):
    return puntuar_regalo(10, 1, votos, n, acierto, maximo)


def test_nadie_acierta_nadie_se_lleva_puntos():
    p = puntuar({2: 3, 3: 2, 4: None, 5: 2})
    assert (p.acertantes, p.puntos_por_acierto, p.puntos_dueno) == ([], 0, 0)


def test_uno_acierta_el_dueno_se_lleva_el_maximo():
    p = puntuar({2: 1, 3: 2, 4: 5, 5: 2})
    assert (p.acertantes, p.puntos_por_acierto, p.puntos_dueno) == ([2], 2, 5)


def test_cada_acierto_mas_resta_un_punto_al_dueno():
    assert puntuar({2: 1, 3: 1, 4: 5, 5: 2}).puntos_dueno == 4
    assert puntuar({2: 1, 3: 1, 4: 1, 5: 2}).puntos_dueno == 3


def test_si_aciertan_todos_el_dueno_no_se_lleva_nada():
    p = puntuar({2: 1, 3: 1, 4: 1, 5: 1})
    assert (len(p.acertantes), p.puntos_por_acierto, p.puntos_dueno) == (4, 2, 0)


def test_los_puntos_del_dueno_no_bajan_de_cero():
    p = puntuar({j: 1 for j in range(2, 10)} | {10: 2}, n=11, maximo=3)
    assert p.puntos_dueno == 0


def test_el_voto_del_dueno_no_cuenta():
    p = puntuar({1: None, 2: 1})
    assert p.acertantes == [2]


def test_ejemplo_del_plan_10_jugadores_2_aciertan():
    votos = {2: 1, 3: 1} | {j: 2 for j in range(4, 11)}
    p = puntuar(votos, n=10)
    assert (p.puntos_por_acierto, p.puntos_dueno) == (2, 4)


def test_valores_configurables():
    p = puntuar({2: 1}, acierto=3, maximo=7)
    assert (p.puntos_por_acierto, p.puntos_dueno) == (3, 7)


def test_clasificacion_suma_y_ordena():
    puntos = [
        PuntosRegalo(1, dueno_id=1, acertantes=[2], puntos_por_acierto=2, puntos_dueno=5),
        PuntosRegalo(2, dueno_id=2, acertantes=[1, 3], puntos_por_acierto=2, puntos_dueno=4),
        PuntosRegalo(3, dueno_id=3, acertantes=[], puntos_por_acierto=0, puntos_dueno=0),
    ]
    filas = clasificar([1, 2, 3], puntos)
    assert [(f.jugador_id, f.puntos, f.puesto) for f in filas] == [(1, 7, 1), (2, 6, 2), (3, 2, 3)]
    assert (filas[0].aciertos, filas[0].puntos_aciertos, filas[0].puntos_dueno) == (1, 2, 5)
    assert filas[0].regalos_acertados == [2]


def test_empatados_comparten_puesto():
    puntos = [
        PuntosRegalo(1, dueno_id=1, acertantes=[2, 3], puntos_por_acierto=2, puntos_dueno=4),
    ]
    filas = clasificar([1, 2, 3, 4], puntos)
    assert [(f.jugador_id, f.puntos, f.puesto) for f in filas] == [(1, 4, 1), (2, 2, 2), (3, 2, 2), (4, 0, 4)]
