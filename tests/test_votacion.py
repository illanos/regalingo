"""Tests de la lógica de la votación, sin pasar por la web."""

import pytest
from sqlmodel import Session, select

from app.bd import crear_motor, crear_tablas
from app.inscripcion import alta_jugador_papel, anadir_regalos_admin, guardar_regalo_jugador, unir_jugador_movil
from app.modelos import Estado, Voto
from app.partida import ErrorPartida, avanzar, crear_regalingo, votos_que_faltan
from app.votacion import (
    ES_MIO,
    estado_votos,
    puede_decir_es_mio,
    regalo_por_numero,
    regalos_a_votar,
    rellenar_votos,
    siguiente_pendiente,
    votar,
    votos_de,
)


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    crear_tablas(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


@pytest.fixture
def partida(sesion, ajustes):
    """Ana (móvil, añadió su regalo), Bea (móvil) y Carlos (papel); 4 jugadores con Dani (móvil)."""
    r = crear_regalingo(sesion, "Navidad")
    ana = unir_jugador_movil(sesion, r, "Ana")
    bea = unir_jugador_movil(sesion, r, "Bea")
    dani = unir_jugador_movil(sesion, r, "Dani")
    carlos = alta_jugador_papel(sesion, r, "Carlos")
    suyo = guardar_regalo_jugador(sesion, r, ana, None, ajustes.carpeta_fotos, 20)
    anadir_regalos_admin(sesion, r, [], 3, ajustes.carpeta_fotos, 20)
    avanzar(sesion, r)
    assert r.estado == Estado.VOTACION
    return r, ana, bea, carlos, dani, suyo


def numeros(regalos):
    return [g.numero for g in regalos]


def test_cada_uno_vota_todos_menos_el_que_anadio(sesion, partida):
    r, ana, bea, *_, suyo = partida
    assert suyo.numero not in numeros(regalos_a_votar(sesion, r, ana))
    assert len(regalos_a_votar(sesion, r, ana)) == 3
    assert len(regalos_a_votar(sesion, r, bea)) == 4
    assert not puede_decir_es_mio(sesion, ana)
    assert puede_decir_es_mio(sesion, bea)


def test_votar_y_cambiar_el_voto(sesion, partida):
    r, ana, bea, carlos, *_ = partida
    g = regalos_a_votar(sesion, r, bea)[0]
    votar(sesion, r, bea, g, str(ana.id))
    votar(sesion, r, bea, g, str(carlos.id))
    assert votos_de(sesion, bea)[g.id].votado_id == carlos.id
    assert len(votos_de(sesion, bea)) == 1


def test_se_cuentan_los_cambios_de_voto_del_movil(sesion, partida):
    r, ana, bea, carlos, dani, _ = partida
    g1, g2 = regalos_a_votar(sesion, r, bea)[:2]
    votar(sesion, r, bea, g1, str(ana.id))
    votar(sesion, r, bea, g1, str(ana.id))  # el mismo voto otra vez no es un cambio
    assert bea.cambios_voto == 0
    votar(sesion, r, bea, g1, str(carlos.id))
    assert bea.cambios_voto == 1
    votar(sesion, r, bea, g2, str(carlos.id))  # mueve el nombre de un regalo a otro
    assert bea.cambios_voto == 2
    rellenar_votos(sesion, r, bea, {g1.id: str(dani.id)})  # los del administrador no cuentan
    assert bea.cambios_voto == 2


def test_elegir_un_nombre_ya_usado_lo_mueve(sesion, partida):
    r, ana, bea, *_ = partida
    g1, g2 = regalos_a_votar(sesion, r, bea)[:2]
    votar(sesion, r, bea, g1, str(ana.id))
    pendientes = votar(sesion, r, bea, g2, str(ana.id))
    assert numeros(pendientes) == [g1.numero]
    assert list(votos_de(sesion, bea)) == [g2.id]


def test_es_el_mio_se_mueve_igual(sesion, partida):
    r, _, bea, *_ = partida
    g1, g2 = regalos_a_votar(sesion, r, bea)[:2]
    votar(sesion, r, bea, g1, ES_MIO)
    assert numeros(votar(sesion, r, bea, g2, ES_MIO)) == [g1.numero]
    assert votos_de(sesion, bea)[g2.id].es_mio


def test_es_el_mio_vale_en_cualquier_regalo_aunque_lo_anadiera_otro(sesion, partida):
    """El botón sale en todos: si no, se sabría qué regalos añadieron los jugadores."""
    r, _, bea, *_, suyo = partida
    votar(sesion, r, bea, suyo, ES_MIO)
    assert votos_de(sesion, bea)[suyo.id].es_mio


def test_quien_anadio_su_regalo_no_puede_decir_es_el_mio(sesion, partida):
    r, ana, *_ = partida
    with pytest.raises(ErrorPartida):
        votar(sesion, r, ana, regalos_a_votar(sesion, r, ana)[0], ES_MIO)


def test_no_se_vota_el_regalo_que_anadio_uno_mismo(sesion, partida):
    r, ana, bea, *_, suyo = partida
    with pytest.raises(ErrorPartida, match="No puedes votar ese regalo"):
        votar(sesion, r, ana, suyo, str(bea.id))


def test_no_votarse_a_si_mismo_ni_a_desconocidos(sesion, partida):
    r, _, bea, *_ = partida
    g = regalos_a_votar(sesion, r, bea)[0]
    with pytest.raises(ErrorPartida, match="ti mismo"):
        votar(sesion, r, bea, g, str(bea.id))
    with pytest.raises(ErrorPartida, match="no existe"):
        votar(sesion, r, bea, g, "9999")
    with pytest.raises(ErrorPartida, match="no existe"):
        votar(sesion, r, bea, g, "texto")


def test_no_se_vota_fuera_de_la_votacion(sesion, partida):
    r, ana, bea, *_ = partida
    r.estado = Estado.REVELACION
    with pytest.raises(ErrorPartida, match="cerrada"):
        votar(sesion, r, bea, regalos_a_votar(sesion, r, bea)[0], str(ana.id))


def test_regalo_por_numero(sesion, partida):
    r, *_ = partida
    assert regalo_por_numero(sesion, r, 1).numero == 1
    with pytest.raises(ErrorPartida):
        regalo_por_numero(sesion, r, 99)


def test_siguiente_pendiente(sesion, partida):
    r, ana, bea, *_ = partida
    assert siguiente_pendiente(sesion, r, bea).numero == 1
    votar(sesion, r, bea, regalo_por_numero(sesion, r, 2), str(ana.id))
    assert siguiente_pendiente(sesion, r, bea, despues_de=1).numero == 3
    assert siguiente_pendiente(sesion, r, bea, despues_de=4).numero == 1


# --- Votos introducidos por el administrador ---


def test_votos_en_papel(sesion, partida):
    r, ana, bea, carlos, dani, _ = partida
    g = regalos_a_votar(sesion, r, carlos)
    rellenar_votos(
        sesion, r, carlos, {g[0].id: str(ana.id), g[1].id: str(bea.id), g[2].id: ES_MIO, g[3].id: ""}
    )
    votos = votos_de(sesion, carlos)
    assert len(votos) == 3 and all(v.introducido_por_admin for v in votos.values())
    # Volver a guardar sustituye todos sus votos.
    rellenar_votos(sesion, r, carlos, {g[3].id: str(dani.id)})
    assert list(votos_de(sesion, carlos)) == [g[3].id]


def test_votos_en_papel_con_nombres_repetidos(sesion, partida):
    r, ana, _, carlos, *_ = partida
    g = regalos_a_votar(sesion, r, carlos)
    with pytest.raises(ErrorPartida, match=r"Ana está en varios regalos \(.*\): cada nombre solo una vez"):
        rellenar_votos(sesion, r, carlos, {g[0].id: str(ana.id), g[1].id: str(ana.id)})
    assert votos_de(sesion, carlos) == {}


def test_rellenar_los_que_faltan_a_un_jugador_con_movil(sesion, partida):
    r, ana, bea, carlos, dani, _ = partida
    g = regalos_a_votar(sesion, r, bea)
    votar(sesion, r, bea, g[0], str(ana.id))
    rellenar_votos(sesion, r, bea, {g[1].id: str(carlos.id), g[2].id: ""})
    votos = votos_de(sesion, bea)
    assert votos[g[0].id].votado_id == ana.id and not votos[g[0].id].introducido_por_admin
    assert votos[g[1].id].introducido_por_admin


def test_rellenar_no_toca_ni_repite_los_votos_del_movil(sesion, partida):
    r, ana, bea, *_ = partida
    g = regalos_a_votar(sesion, r, bea)
    votar(sesion, r, bea, g[0], str(ana.id))
    with pytest.raises(ErrorPartida, match="ya estaba votado"):
        rellenar_votos(sesion, r, bea, {g[0].id: ""})
    with pytest.raises(ErrorPartida, match="ya ha usado Ana"):
        rellenar_votos(sesion, r, bea, {g[1].id: str(ana.id)})


# --- Lo que ve el administrador ---


def test_estado_de_los_votos_no_delata_el_regalo_que_anadio_cada_uno(sesion, partida):
    r, ana, bea, *_, suyo = partida
    votar(sesion, r, bea, regalos_a_votar(sesion, r, bea)[0], str(ana.id))
    estado = {e.jugador.nombre: e for e in estado_votos(sesion, r)}
    # El regalo de Ana sale como completo: no se distingue de un voto.
    assert estado["Ana"].completos == {suyo.id} and estado["Ana"].faltan == 3
    assert estado["Bea"].faltan == 3
    # Coincide con lo que se usa para decidir si se puede cerrar la votación.
    faltan = votos_que_faltan(sesion, r)
    assert all(faltan[e.jugador.id] == e.faltan for e in estado.values())


def test_votos_completos_permiten_cerrar_sin_confirmar(sesion, partida):
    r, ana, bea, carlos, dani, _ = partida
    jugadores = [ana, bea, carlos, dani]
    for votante in jugadores:
        a_votar = regalos_a_votar(sesion, r, votante)
        otros = [j for j in jugadores if j.id != votante.id]
        elecciones = {g.id: str(o.id) for g, o in zip(a_votar, otros, strict=False)}
        if len(a_votar) > len(otros):  # a quien no añadió su regalo le sobra uno: "Es el mío"
            elecciones[a_votar[-1].id] = ES_MIO
        if votante.id == carlos.id:
            rellenar_votos(sesion, r, votante, elecciones)
        else:
            for g in a_votar:
                votar(sesion, r, votante, g, elecciones[g.id])
    assert all(n == 0 for n in votos_que_faltan(sesion, r).values())
    avanzar(sesion, r)
    assert r.estado == Estado.REVELACION
    assert len(sesion.exec(select(Voto)).all()) == 3 + 4 + 4 + 4
