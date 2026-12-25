"""Tests de la lógica de la inscripción, sin pasar por la web."""

import pytest
from sqlmodel import Session, select

from app.bd import crear_motor, crear_tablas
from app.fotos import ErrorFoto
from app.inscripcion import (
    alta_jugador_papel,
    anadir_regalos_admin,
    borrar_jugador,
    borrar_regalo,
    guardar_regalo_jugador,
    jugador_por_token,
    regalo_anadido_por,
    renombrar_jugador,
    unir_jugador_movil,
)
from app.modelos import Estado, Regalo, SubidoPor, TipoJugador
from app.partida import ErrorPartida, crear_regalingo, regalos
from tests.utilidades import foto


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    crear_tablas(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


@pytest.fixture
def regalingo(sesion):
    return crear_regalingo(sesion, "Navidad")


@pytest.fixture
def fotos(ajustes):
    ajustes.carpeta_fotos.mkdir(parents=True, exist_ok=True)
    return ajustes.carpeta_fotos


def ficheros(carpeta):
    return sorted(p.name for p in carpeta.iterdir())


# --- Jugadores ---


def test_unirse_desde_el_movil(sesion, regalingo):
    j = unir_jugador_movil(sesion, regalingo, "  Ana   María ")
    assert j.nombre == "Ana María"
    assert j.tipo == TipoJugador.MOVIL and j.token
    assert jugador_por_token(sesion, regalingo, j.token).id == j.id
    assert jugador_por_token(sesion, regalingo, "otro") is None
    assert jugador_por_token(sesion, regalingo, None) is None


def test_el_token_solo_vale_en_su_regalingo(sesion, regalingo):
    j = unir_jugador_movil(sesion, regalingo, "Ana")
    otro = crear_regalingo(sesion, "Reyes")
    assert jugador_por_token(sesion, otro, j.token) is None


def test_jugador_en_papel(sesion, regalingo):
    j = alta_jugador_papel(sesion, regalingo, "Carlos")
    assert j.tipo == TipoJugador.PAPEL and j.token is None


def test_nombre_repetido(sesion, regalingo):
    unir_jugador_movil(sesion, regalingo, "Ana")
    with pytest.raises(ErrorPartida, match="Ya hay alguien llamado «ana»"):
        alta_jugador_papel(sesion, regalingo, "ana")


@pytest.mark.parametrize("nombre", ["", "   ", "x" * 31])
def test_nombre_no_valido(sesion, regalingo, nombre):
    with pytest.raises(ErrorPartida):
        unir_jugador_movil(sesion, regalingo, nombre)


def test_no_se_une_nadie_fuera_de_la_inscripcion(sesion, regalingo):
    regalingo.estado = Estado.VOTACION
    with pytest.raises(ErrorPartida, match="cerrada"):
        unir_jugador_movil(sesion, regalingo, "Ana")
    with pytest.raises(ErrorPartida, match="cerrada"):
        alta_jugador_papel(sesion, regalingo, "Ana")


def test_renombrar(sesion, regalingo):
    ana = unir_jugador_movil(sesion, regalingo, "Ana")
    unir_jugador_movil(sesion, regalingo, "Bea")
    renombrar_jugador(sesion, regalingo, ana.id, "Ana G.")
    assert ana.nombre == "Ana G."
    with pytest.raises(ErrorPartida, match="Ya hay alguien"):
        renombrar_jugador(sesion, regalingo, ana.id, "Bea")


def test_no_se_toca_un_jugador_de_otro_regalingo(sesion, regalingo, fotos):
    otro = crear_regalingo(sesion, "Reyes")
    ana = unir_jugador_movil(sesion, otro, "Ana")
    with pytest.raises(ErrorPartida, match="no existe"):
        renombrar_jugador(sesion, regalingo, ana.id, "X")
    with pytest.raises(ErrorPartida, match="no existe"):
        borrar_jugador(sesion, regalingo, ana.id, fotos)


def test_borrar_jugador_borra_el_regalo_que_anadio(sesion, regalingo, fotos):
    ana = unir_jugador_movil(sesion, regalingo, "Ana")
    guardar_regalo_jugador(sesion, regalingo, ana, foto(), fotos, 20)
    anadir_regalos_admin(sesion, regalingo, [], 1, fotos, 20)
    borrar_jugador(sesion, regalingo, ana.id, fotos)
    assert [g.subido_por for g in regalos(sesion, regalingo)] == [SubidoPor.ADMIN]
    assert ficheros(fotos) == []


# --- Regalos ---


def test_admin_anade_regalos_con_y_sin_foto(sesion, regalingo, fotos):
    n = anadir_regalos_admin(sesion, regalingo, [foto(), foto("PNG")], 2, fotos, 20)
    assert n == 4
    lista = regalos(sesion, regalingo)
    assert sum(1 for g in lista if g.foto) == 2
    assert all(g.subido_por == SubidoPor.ADMIN and g.propietario_id is None for g in lista)
    assert len(ficheros(fotos)) == 4  # grande y miniatura de cada foto


def test_admin_sin_nada_que_anadir(sesion, regalingo, fotos):
    with pytest.raises(ErrorPartida):
        anadir_regalos_admin(sesion, regalingo, [], 0, fotos, 20)


def test_si_una_foto_falla_no_se_anade_ninguna(sesion, regalingo, fotos):
    with pytest.raises(ErrorFoto):
        anadir_regalos_admin(sesion, regalingo, [foto(), b"basura"], 1, fotos, 20)
    assert regalos(sesion, regalingo) == []
    assert ficheros(fotos) == []


def test_jugador_anade_su_regalo_queda_identificado(sesion, regalingo, fotos):
    ana = unir_jugador_movil(sesion, regalingo, "Ana")
    g = guardar_regalo_jugador(sesion, regalingo, ana, foto(), fotos, 20)
    assert g.subido_por == SubidoPor.JUGADOR and g.propietario_id == ana.id and g.foto
    assert regalo_anadido_por(sesion, ana).id == g.id


def test_jugador_cambia_la_foto_de_su_regalo(sesion, regalingo, fotos):
    ana = unir_jugador_movil(sesion, regalingo, "Ana")
    primero = guardar_regalo_jugador(sesion, regalingo, ana, foto(), fotos, 20)
    foto_vieja = primero.foto
    segundo = guardar_regalo_jugador(sesion, regalingo, ana, foto("PNG"), fotos, 20)
    assert segundo.id == primero.id and segundo.foto != foto_vieja
    assert len(ficheros(fotos)) == 2
    assert len(sesion.exec(select(Regalo)).all()) == 1


def test_jugador_anade_su_regalo_sin_foto(sesion, regalingo, fotos):
    ana = unir_jugador_movil(sesion, regalingo, "Ana")
    g = guardar_regalo_jugador(sesion, regalingo, ana, None, fotos, 20)
    assert g.foto is None and g.propietario_id == ana.id


def test_borrar_regalo_borra_sus_fotos(sesion, regalingo, fotos):
    anadir_regalos_admin(sesion, regalingo, [foto()], 0, fotos, 20)
    borrar_regalo(sesion, regalingo, regalos(sesion, regalingo)[0].id, fotos)
    assert regalos(sesion, regalingo) == [] and ficheros(fotos) == []


def test_regalos_solo_en_la_inscripcion(sesion, regalingo, fotos):
    ana = unir_jugador_movil(sesion, regalingo, "Ana")
    anadir_regalos_admin(sesion, regalingo, [], 1, fotos, 20)
    regalingo.estado = Estado.VOTACION
    with pytest.raises(ErrorPartida, match="cerrada"):
        anadir_regalos_admin(sesion, regalingo, [], 1, fotos, 20)
    with pytest.raises(ErrorPartida, match="cerrada"):
        guardar_regalo_jugador(sesion, regalingo, ana, None, fotos, 20)
    with pytest.raises(ErrorPartida, match="cerrada"):
        borrar_regalo(sesion, regalingo, regalos(sesion, regalingo)[0].id, fotos)
