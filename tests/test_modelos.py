import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.bd import crear_motor, crear_tablas
from app.modelos import (
    Estado,
    Jugador,
    PremioEspecial,
    Regalingo,
    Regalo,
    SubidoPor,
    TipoJugador,
    Voto,
)


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    crear_tablas(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


def nuevo_regalingo(sesion, codigo="ABC123") -> Regalingo:
    r = Regalingo(nombre="Navidad", codigo=codigo, admin_token=f"token-{codigo}")
    sesion.add(r)
    sesion.commit()
    return r


def nuevo_jugador(sesion, regalingo, nombre, **kw) -> Jugador:
    j = Jugador(regalingo_id=regalingo.id, nombre=nombre, **kw)
    sesion.add(j)
    sesion.commit()
    return j


def nuevo_regalo(sesion, regalingo, **kw) -> Regalo:
    kw.setdefault("subido_por", SubidoPor.ADMIN)
    g = Regalo(regalingo_id=regalingo.id, **kw)
    sesion.add(g)
    sesion.commit()
    return g


def votar(sesion, regalingo, votante, regalo, votado=None, es_mio=False) -> Voto:
    v = Voto(
        regalingo_id=regalingo.id,
        votante_id=votante.id,
        regalo_id=regalo.id,
        votado_id=votado.id if votado else None,
        es_mio=es_mio,
    )
    sesion.add(v)
    sesion.commit()
    return v


def falla(sesion, funcion, *args, **kw):
    """Comprueba que la base de datos rechaza la operación."""
    with pytest.raises(IntegrityError):
        funcion(sesion, *args, **kw)
    sesion.rollback()


@pytest.fixture
def partida(sesion):
    """Un regalingo con tres jugadores (Ana, Bea y Carlos) y tres regalos."""
    r = nuevo_regalingo(sesion)
    ana = nuevo_jugador(sesion, r, "Ana", token="t-ana")
    bea = nuevo_jugador(sesion, r, "Bea", token="t-bea")
    carlos = nuevo_jugador(sesion, r, "Carlos", tipo=TipoJugador.PAPEL)
    regalos = [nuevo_regalo(sesion, r, numero=n) for n in (1, 2, 3)]
    return r, (ana, bea, carlos), regalos


# --- Regalingo ---


def test_valores_por_defecto(sesion):
    r = nuevo_regalingo(sesion)
    assert r.estado == Estado.INSCRIPCION
    assert (r.top_n, r.puntos_acierto, r.puntos_dueno_max) == (5, 2, 5)
    assert r.creado_en is not None


def test_codigo_unico(sesion):
    nuevo_regalingo(sesion, "AAA")
    with pytest.raises(IntegrityError):
        sesion.add(Regalingo(nombre="Otro", codigo="AAA", admin_token="otro"))
        sesion.commit()


# --- Jugadores ---


def test_nombre_unico_sin_distinguir_mayusculas(sesion):
    r = nuevo_regalingo(sesion)
    nuevo_jugador(sesion, r, "Ana")
    falla(sesion, nuevo_jugador, r, "ana")


def test_mismo_nombre_en_otro_regalingo(sesion):
    r1 = nuevo_regalingo(sesion, "AAA")
    r2 = nuevo_regalingo(sesion, "BBB")
    nuevo_jugador(sesion, r1, "Ana")
    nuevo_jugador(sesion, r2, "Ana")


def test_jugadores_de_papel_sin_token(sesion):
    r = nuevo_regalingo(sesion)
    nuevo_jugador(sesion, r, "Carlos", tipo=TipoJugador.PAPEL)
    nuevo_jugador(sesion, r, "Dani", tipo=TipoJugador.PAPEL)


# --- Regalos ---


def test_regalos_sin_numero_durante_la_inscripcion(sesion):
    r = nuevo_regalingo(sesion)
    nuevo_regalo(sesion, r)
    nuevo_regalo(sesion, r)


def test_numero_de_regalo_unico(sesion):
    r = nuevo_regalingo(sesion)
    nuevo_regalo(sesion, r, numero=1)
    falla(sesion, nuevo_regalo, r, numero=1)


def test_un_regalo_por_jugador(partida, sesion):
    r, (ana, _, _), _ = partida
    nuevo_regalo(sesion, r, subido_por=SubidoPor.JUGADOR, propietario_id=ana.id)
    falla(sesion, nuevo_regalo, r, subido_por=SubidoPor.JUGADOR, propietario_id=ana.id)


# --- Votos ---


def test_voto_valido(partida, sesion):
    r, (ana, bea, _), regalos = partida
    votar(sesion, r, ana, regalos[0], bea)
    votar(sesion, r, ana, regalos[1], es_mio=True)
    assert len(sesion.exec(select(Voto)).all()) == 2


def test_un_voto_por_regalo(partida, sesion):
    r, (ana, bea, carlos), regalos = partida
    votar(sesion, r, ana, regalos[0], bea)
    falla(sesion, votar, r, ana, regalos[0], carlos)


def test_cada_nombre_una_sola_vez(partida, sesion):
    r, (ana, bea, _), regalos = partida
    votar(sesion, r, ana, regalos[0], bea)
    falla(sesion, votar, r, ana, regalos[1], bea)


def test_no_votarse_a_si_mismo(partida, sesion):
    r, (ana, _, _), regalos = partida
    falla(sesion, votar, r, ana, regalos[0], ana)


def test_un_solo_es_el_mio(partida, sesion):
    r, (ana, _, _), regalos = partida
    votar(sesion, r, ana, regalos[0], es_mio=True)
    falla(sesion, votar, r, ana, regalos[1], es_mio=True)


def test_es_el_mio_no_lleva_nombre(partida, sesion):
    r, (ana, bea, _), regalos = partida
    falla(sesion, votar, r, ana, regalos[0], bea, es_mio=True)


def test_voto_normal_lleva_nombre(partida, sesion):
    r, (ana, _, _), regalos = partida
    falla(sesion, votar, r, ana, regalos[0])


def test_dos_jugadores_pueden_decir_es_el_mio_del_mismo_regalo(partida, sesion):
    """No se bloquea: avisarlo delataría que el regalo es de otro. Se resuelve en la revelación."""
    r, (ana, bea, _), regalos = partida
    votar(sesion, r, ana, regalos[0], es_mio=True)
    votar(sesion, r, bea, regalos[0], es_mio=True)


# --- Borrados ---


def test_borrar_regalingo_borra_todo(partida, sesion):
    r, (ana, bea, _), regalos = partida
    votar(sesion, r, ana, regalos[0], bea)
    sesion.add(PremioEspecial(regalingo_id=r.id, tipo="ojo_de_halcon", jugador_id=ana.id))
    sesion.commit()

    sesion.delete(r)
    sesion.commit()

    for modelo in (Jugador, Regalo, Voto, PremioEspecial):
        assert sesion.exec(select(modelo)).all() == []


def test_borrar_jugador_deja_su_regalo_sin_dueno_y_borra_sus_votos(partida, sesion):
    r, (ana, bea, _), regalos = partida
    regalos[0].propietario_id = ana.id
    sesion.commit()
    votar(sesion, r, ana, regalos[1], bea)
    votar(sesion, r, bea, regalos[2], ana)

    sesion.delete(ana)
    sesion.commit()

    sesion.refresh(regalos[0])
    assert regalos[0].propietario_id is None
    assert sesion.exec(select(Voto)).all() == []


# --- Arranque ---


def test_la_app_crea_la_base_de_datos(ajustes, cliente):
    assert ajustes.ruta_bd.is_file()
