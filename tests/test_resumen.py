"""Resumen final de cada jugador."""

import pytest
from sqlmodel import Session

from app.bd import crear_motor, crear_tablas
from app.partida import avanzar
from app.partida import ErrorPartida
from app.resumen import orden_del_pase, poner_en_pantalla, resumen_jugador, siguiente_en_pantalla
from app.tombola import empezar_tombola, marcar_sacado, tombola
from tests.test_tombola import preparar, terminar_ceremonia


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    crear_tablas(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


@pytest.fixture
def terminada(sesion, ajustes):
    """Ana, Bea y Carlos lo aciertan todo; Dani (papel) no vota. 20 premios. Partida terminada."""
    r, js = preparar(sesion, ajustes)
    terminar_ceremonia(sesion, r)
    empezar_tombola(sesion, r)
    while not tombola(sesion, r).completa:
        marcar_sacado(sesion, r)
    avanzar(sesion, r)
    return r, dict(zip(["Ana", "Bea", "Carlos", "Dani"], js, strict=True))


def test_resumen_de_quien_lo_acierta_todo(sesion, terminada):
    r, js = terminada
    res = resumen_jugador(sesion, r, js["Ana"])
    assert res.fila.puesto == 1 and res.n_jugadores == 4
    assert len(res.adivinanzas) == 3  # todos los regalos menos el suyo
    assert res.aciertos == 3 and res.frase_aciertos.startswith("¡Pleno!")
    assert all(a.acierto and a.votado == a.dueno for a in res.adivinanzas)
    assert res.frase_puesto == "¡Has ganado el Regalingo!"
    assert res.animal.emoji == "🐘"
    # Su regalo lo adivinaron Bea y Carlos; Dani no votó.
    assert res.mi_regalo.acertantes == ["Bea", "Carlos"]
    assert res.mi_regalo.sospechosos == []
    assert res.mi_regalo.n_votantes == 3
    assert res.trofeos  # todo el mundo tiene al menos uno
    assert res.hay_tombola and res.premios.total >= 1


def test_resumen_de_quien_no_vota(sesion, terminada):
    r, js = terminada
    res = resumen_jugador(sesion, r, js["Dani"])
    assert res.aciertos == 0 and res.frase_aciertos.startswith("Ni uno")
    assert all(a.votado is None and not a.dijo_es_mio for a in res.adivinanzas)
    assert res.mi_regalo.acertantes == ["Ana", "Bea", "Carlos"]
    assert res.frase_regalo == "Todo el mundo sabía que era tuyo 😅"
    assert res.fila.puesto == res.n_jugadores
    assert len(res.trofeos) >= 1


def test_sin_tombola(sesion, ajustes):
    r, js = preparar(sesion, ajustes, n_premios=0)
    terminar_ceremonia(sesion, r)
    avanzar(sesion, r)
    res = resumen_jugador(sesion, r, js[0])
    assert not res.hay_tombola and res.premios is None


def test_pase_de_resumenes_del_ultimo_al_primero(sesion, terminada):
    r, js = terminada
    orden = orden_del_pase(sesion, r)
    assert orden[-1] in (js["Ana"].id, js["Bea"].id, js["Carlos"].id)  # empatados en el 1.º
    assert orden[0] == js["Dani"].id  # último
    siguiente_en_pantalla(sesion, r)
    assert r.resumen_en_pantalla == orden[0]
    siguiente_en_pantalla(sesion, r)
    assert r.resumen_en_pantalla == orden[1]
    poner_en_pantalla(sesion, r, orden[-1])
    siguiente_en_pantalla(sesion, r)
    assert r.resumen_en_pantalla is None  # después del último, se quita
    with pytest.raises(ErrorPartida):
        poner_en_pantalla(sesion, r, 9999)


def test_el_pase_solo_al_terminar(sesion, ajustes):
    r, _ = preparar(sesion, ajustes)
    with pytest.raises(ErrorPartida, match="al terminar"):
        siguiente_en_pantalla(sesion, r)


# --- Web ---


def test_el_resumen_solo_se_ve_al_terminar(cliente, movil, nuevo, sesion):
    r = nuevo()
    movil.post(f"/r/{r.codigo}/unirse", data={"nombre": "Ana"})
    respuesta = movil.get(f"/r/{r.codigo}/resumen", follow_redirects=False)
    assert respuesta.status_code == 303
    assert "Ver tu resumen" not in movil.get(f"/r/{r.codigo}").text
    assert cliente.get(f"/admin/{r.admin_token}/resumen/1", follow_redirects=False).status_code == 303
