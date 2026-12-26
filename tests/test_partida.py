"""Tests de la lógica de la partida, sin pasar por la web."""

import pytest
from sqlmodel import Session

from app.bd import crear_motor, crear_tablas
from app.modelos import Estado, Jugador, Regalo, SubidoPor, TipoJugador, Voto
from app.partida import (
    ALFABETO_CODIGO,
    ErrorPartida,
    actualizar_ajustes,
    avanzar,
    buscar_por_codigo,
    crear_regalingo,
    paso_siguiente,
    regalos,
    votos_que_faltan,
)


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    crear_tablas(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


def con_jugadores_y_regalos(sesion, n_jugadores, n_regalos):
    r = crear_regalingo(sesion, "Navidad")
    js = []
    for i in range(n_jugadores):
        j = Jugador(regalingo_id=r.id, nombre=f"J{i}", tipo=TipoJugador.PAPEL)
        sesion.add(j)
        js.append(j)
    for _ in range(n_regalos):
        sesion.add(Regalo(regalingo_id=r.id, subido_por=SubidoPor.ADMIN))
    sesion.commit()
    return r, js


def test_crear_regalingo(sesion):
    r = crear_regalingo(sesion, "  Navidad  ")
    assert r.nombre == "Navidad"
    assert len(r.codigo) == 6 and set(r.codigo) <= set(ALFABETO_CODIGO)
    assert len(r.admin_token) >= 20
    assert r.estado == Estado.INSCRIPCION


def test_crear_regalingo_sin_nombre(sesion):
    with pytest.raises(ErrorPartida):
        crear_regalingo(sesion, "   ")


def test_buscar_por_codigo_sin_distinguir_mayusculas(sesion):
    r = crear_regalingo(sesion, "Navidad")
    assert buscar_por_codigo(sesion, f" {r.codigo.lower()} ").id == r.id
    assert buscar_por_codigo(sesion, "NOEXISTE") is None


# --- Inscripción → Votación ---


def test_hacen_falta_tres_jugadores(sesion):
    r, _ = con_jugadores_y_regalos(sesion, 2, 2)
    paso = paso_siguiente(sesion, r)
    assert not paso.posible
    assert any("al menos 3" in b for b in paso.bloqueos)


def test_tantos_regalos_como_jugadores(sesion):
    r, _ = con_jugadores_y_regalos(sesion, 3, 2)
    paso = paso_siguiente(sesion, r)
    assert paso.bloqueos == ["Hay 3 jugadores y 2 regalos: tiene que haber los mismos."]
    with pytest.raises(ErrorPartida):
        avanzar(sesion, r)
    assert r.estado == Estado.INSCRIPCION


def test_abrir_la_votacion_numera_los_regalos_al_azar(sesion):
    r, _ = con_jugadores_y_regalos(sesion, 4, 4)
    assert all(g.numero is None for g in regalos(sesion, r))
    avanzar(sesion, r)
    assert r.estado == Estado.VOTACION
    assert sorted(g.numero for g in regalos(sesion, r)) == [1, 2, 3, 4]


def test_el_orden_de_los_regalos_es_aleatorio(sesion):
    """Con 6 regalos, 20 partidas no pueden salir todas en el orden en que se añadieron."""
    ordenes = set()
    for _ in range(20):
        r, _ = con_jugadores_y_regalos(sesion, 6, 6)
        avanzar(sesion, r)
        por_creacion = sorted(regalos(sesion, r), key=lambda g: g.id)
        ordenes.add(tuple(g.numero for g in por_creacion))
    assert len(ordenes) > 1


# --- Votación → Revelación ---


def test_votos_que_faltan(sesion):
    r, (a, b, c) = con_jugadores_y_regalos(sesion, 3, 2)
    # c añade su propio regalo: a c no le sale para votar.
    suyo = Regalo(regalingo_id=r.id, subido_por=SubidoPor.JUGADOR, propietario_id=c.id)
    sesion.add(suyo)
    sesion.commit()
    g1, g2 = [g for g in regalos(sesion, r) if g.subido_por == SubidoPor.ADMIN]
    sesion.add(Voto(regalingo_id=r.id, votante_id=a.id, regalo_id=g1.id, votado_id=b.id))
    sesion.add(Voto(regalingo_id=r.id, votante_id=a.id, regalo_id=g2.id, es_mio=True))
    sesion.add(Voto(regalingo_id=r.id, votante_id=c.id, regalo_id=g1.id, votado_id=a.id))
    sesion.commit()
    assert votos_que_faltan(sesion, r) == {a.id: 1, b.id: 3, c.id: 1}


def test_cerrar_la_votacion_con_votos_pendientes_pide_confirmacion(sesion):
    r, _ = con_jugadores_y_regalos(sesion, 3, 3)
    avanzar(sesion, r)
    paso = paso_siguiente(sesion, r)
    assert paso.posible and paso.avisos
    with pytest.raises(ErrorPartida, match="Confirma"):
        avanzar(sesion, r)
    avanzar(sesion, r, forzar=True)
    assert r.estado == Estado.REVELACION


# --- Revelación → Premios → Finalizado ---


def test_no_hay_premios_sin_revelar_e_identificar_todo(sesion):
    r, js = con_jugadores_y_regalos(sesion, 3, 3)
    avanzar(sesion, r)
    avanzar(sesion, r, forzar=True)
    paso = paso_siguiente(sesion, r)
    assert paso.bloqueos == ["Quedan 3 regalos por revelar.", "Quedan 3 regalos sin dueño."]

    for g, j in zip(regalos(sesion, r), js, strict=True):
        g.revelado, g.propietario_id = True, j.id
    sesion.commit()
    avanzar(sesion, r)
    assert r.estado == Estado.PREMIOS
    with pytest.raises(ErrorPartida, match="podio"):
        avanzar(sesion, r)  # aún no se ha mostrado el podio ni entregado los trofeos
    avanzar(sesion, r, forzar=True)
    assert r.estado == Estado.FINALIZADO
    assert paso_siguiente(sesion, r).destino is None
    with pytest.raises(ErrorPartida):
        avanzar(sesion, r)


# --- Ajustes ---


def test_actualizar_ajustes(sesion):
    r = crear_regalingo(sesion, "Navidad")
    actualizar_ajustes(sesion, r, "Reyes", 3, 1, 4)
    assert (r.nombre, r.top_n, r.puntos_acierto, r.puntos_dueno_max) == ("Reyes", 3, 1, 4)


@pytest.mark.parametrize("args", [("", 5, 2, 5), ("X", 0, 2, 5), ("X", 5, -1, 5), ("X", 5, 2, -1)])
def test_ajustes_no_validos(sesion, args):
    r = crear_regalingo(sesion, "Navidad")
    with pytest.raises(ErrorPartida):
        actualizar_ajustes(sesion, r, *args)
