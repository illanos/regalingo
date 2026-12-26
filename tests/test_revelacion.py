"""Tests de la lógica de la revelación y del podio, sin pasar por la web."""

import pytest
from sqlmodel import Session

from app.bd import crear_motor, crear_tablas
from app.inscripcion import alta_jugador_papel, anadir_regalos_admin, guardar_regalo_jugador, unir_jugador_movil
from app.modelos import Estado
from app.partida import ErrorPartida, avanzar, crear_regalingo, paso_siguiente, regalos
from app.revelacion import (
    candidatos_dueno,
    clasificacion,
    dueno_propuesto,
    mostrar_regalo,
    mostrar_siguiente_puesto,
    podio,
    puestos_del_podio,
    revelar,
    siguiente_sin_revelar,
    votos_del_regalo,
)
from app.trofeos import MAX_TROFEOS, ceremonia, entregar_siguiente_trofeo
from app.votacion import ES_MIO, votar


@pytest.fixture
def sesion(ajustes):
    motor = crear_motor(ajustes)
    crear_tablas(motor)
    with Session(motor) as s:
        yield s
    motor.dispose()


@pytest.fixture
def partida(sesion, ajustes):
    """Ana añade su regalo; Bea y Carlos no. Bea marca uno como suyo. Votación cerrada."""
    r = crear_regalingo(sesion, "Navidad")
    ana = unir_jugador_movil(sesion, r, "Ana")
    bea = unir_jugador_movil(sesion, r, "Bea")
    carlos = alta_jugador_papel(sesion, r, "Carlos")
    de_ana = guardar_regalo_jugador(sesion, r, ana, None, ajustes.carpeta_fotos, 20)
    anadir_regalos_admin(sesion, r, [], 2, ajustes.carpeta_fotos, 20)
    avanzar(sesion, r)
    de_bea, de_carlos = [g for g in regalos(sesion, r) if g.id != de_ana.id]
    votar(sesion, r, bea, de_bea, ES_MIO)
    votar(sesion, r, bea, de_ana, str(ana.id))  # acierta
    votar(sesion, r, bea, de_carlos, str(carlos.id))  # acierta
    votar(sesion, r, ana, de_bea, str(carlos.id))  # falla
    votar(sesion, r, ana, de_carlos, str(bea.id))  # falla
    avanzar(sesion, r, forzar=True)  # Carlos no ha votado
    assert r.estado == Estado.REVELACION
    return r, ana, bea, carlos, de_ana, de_bea, de_carlos


def test_dueno_propuesto(sesion, partida):
    r, ana, bea, _, de_ana, de_bea, de_carlos = partida
    # Se comparan los ids: dos objetos del modelo caducados tras un commit serían «iguales» con ==.
    propuesto, motivo = dueno_propuesto(sesion, r, de_ana)
    assert (propuesto.id, motivo) == (ana.id, "ya identificado")
    propuesto, motivo = dueno_propuesto(sesion, r, de_bea)
    assert (propuesto.id, motivo) == (bea.id, "lo marcó como suyo")
    propuesto, motivo = dueno_propuesto(sesion, r, de_carlos)
    assert propuesto is None and "nadie lo ha reclamado" in motivo


def test_dos_jugadores_reclaman_el_mismo_regalo(sesion, ajustes):
    r = crear_regalingo(sesion, "Navidad")
    js = [unir_jugador_movil(sesion, r, n) for n in ("Ana", "Bea", "Carlos")]
    anadir_regalos_admin(sesion, r, [], 3, ajustes.carpeta_fotos, 20)
    avanzar(sesion, r)
    g = regalos(sesion, r)[0]
    votar(sesion, r, js[0], g, ES_MIO)
    votar(sesion, r, js[1], g, ES_MIO)
    avanzar(sesion, r, forzar=True)
    propuesto, motivo = dueno_propuesto(sesion, r, g)
    assert propuesto is None and "Ana y Bea" in motivo


def test_candidatos_son_los_que_no_tienen_regalo(sesion, partida):
    r, ana, bea, carlos, de_ana, de_bea, de_carlos = partida
    assert candidatos_dueno(sesion, r, de_bea) == [bea, carlos]
    assert candidatos_dueno(sesion, r, de_ana) == [ana, bea, carlos]
    revelar(sesion, r, de_bea.id, bea.id)
    assert candidatos_dueno(sesion, r, de_carlos) == [carlos]


def test_revelar(sesion, partida):
    r, _, bea, _, _, de_bea, _ = partida
    mostrar_regalo(sesion, r, de_bea.id)
    assert r.regalo_revelando_id == de_bea.id and not de_bea.revelado
    revelar(sesion, r, de_bea.id, bea.id)
    assert de_bea.revelado and de_bea.propietario_id == bea.id


def test_no_se_asigna_a_quien_ya_tiene_regalo(sesion, partida):
    r, ana, _, _, _, de_bea, _ = partida
    with pytest.raises(ErrorPartida, match="ya tiene otro regalo"):
        revelar(sesion, r, de_bea.id, ana.id)


def test_corregir_el_dueno_de_un_regalo_revelado(sesion, partida):
    r, _, bea, carlos, _, de_bea, _ = partida
    revelar(sesion, r, de_bea.id, carlos.id)
    revelar(sesion, r, de_bea.id, bea.id)
    assert de_bea.propietario_id == bea.id


def test_siguiente_sin_revelar(sesion, partida):
    r, ana, *_ = partida
    primero = siguiente_sin_revelar(sesion, r)
    assert primero.numero == 1
    revelar(sesion, r, primero.id, primero.propietario_id or candidatos_dueno(sesion, r, primero)[0].id)
    assert siguiente_sin_revelar(sesion, r).numero == 2


def test_votos_publicos_del_regalo(sesion, partida):
    r, ana, bea, _, de_ana, *_ = partida
    revelar(sesion, r, de_ana.id, ana.id)
    votos = votos_del_regalo(sesion, r, de_ana)
    assert [(v.votante.nombre, v.acierto) for v in votos] == [("Bea", True)]


def test_solo_en_la_revelacion(sesion, partida):
    r, _, bea, _, _, de_bea, _ = partida
    r.estado = Estado.PREMIOS
    with pytest.raises(ErrorPartida):
        mostrar_regalo(sesion, r, de_bea.id)
    with pytest.raises(ErrorPartida):
        revelar(sesion, r, de_bea.id, bea.id)


def revelar_todo(sesion, partida):
    r, ana, bea, carlos, de_ana, de_bea, de_carlos = partida
    for g, j in ((de_ana, ana), (de_bea, bea), (de_carlos, carlos)):
        revelar(sesion, r, g.id, j.id)


def test_clasificacion_de_la_partida(sesion, partida):
    """Bea acierta los regalos de Ana y Carlos (2 + 2); de cada uno solo acierta ella: 5 para cada dueño."""
    r, ana, bea, carlos, *_ = partida
    revelar_todo(sesion, partida)
    puntos = {f.jugador_id: (f.puntos, f.puesto) for f in clasificacion(sesion, r)}
    assert puntos == {ana.id: (5, 1), carlos.id: (5, 1), bea.id: (4, 3)}


def test_podio_puesto_a_puesto(sesion, partida):
    r, ana, bea, carlos, *_ = partida
    revelar_todo(sesion, partida)
    avanzar(sesion, r)
    assert r.estado == Estado.PREMIOS
    assert puestos_del_podio(clasificacion(sesion, r), r.top_n) == [3, 1]

    p = podio(sesion, r)
    assert p.visibles == set() and p.siguiente == 3 and not p.completo
    mostrar_siguiente_puesto(sesion, r)
    p = podio(sesion, r)
    assert [f.jugador_id for f in p.filas_visibles()] == [bea.id] and p.siguiente == 1
    mostrar_siguiente_puesto(sesion, r)
    p = podio(sesion, r)
    assert p.completo and len(p.filas_visibles()) == 3
    with pytest.raises(ErrorPartida, match="todos los puestos"):
        mostrar_siguiente_puesto(sesion, r)


def test_top_n_limita_el_podio(sesion, partida):
    r, *_ = partida
    revelar_todo(sesion, partida)
    r.top_n = 1
    avanzar(sesion, r)
    assert puestos_del_podio(clasificacion(sesion, r), r.top_n) == [1]


def test_al_finalizar_se_ve_todo_el_podio(sesion, partida):
    r, *_ = partida
    revelar_todo(sesion, partida)
    avanzar(sesion, r)
    avanzar(sesion, r, forzar=True)
    assert r.estado == Estado.FINALIZADO
    assert podio(sesion, r).completo


# --- Trofeos ---


def test_al_entrar_en_premios_se_reparten_los_trofeos(sesion, partida):
    r, ana, bea, carlos, *_ = partida
    revelar_todo(sesion, partida)
    avanzar(sesion, r)
    c = ceremonia(sesion, r)
    assert c.entregas and c.reveladas == 0
    por_jugador = {j.id: 0 for j in (ana, bea, carlos)}
    for e in c.entregas:
        for g in e.ganadores:
            por_jugador[g.jugador_id] += 1
    assert all(1 <= n <= MAX_TROFEOS for n in por_jugador.values())
    assert [e.orden for e in c.entregas] == list(range(1, len(c.entregas) + 1))
    assert c.entregas[-1].tipo.clave == "pleno"  # Bea acierta todo lo que no es suyo
    assert c.entregas[-1].ganadores[0].nombre == "Bea"


def test_los_trofeos_se_entregan_despues_del_podio(sesion, partida):
    r, ana, bea, *_ = partida
    revelar_todo(sesion, partida)
    avanzar(sesion, r)
    with pytest.raises(ErrorPartida, match="podio"):
        entregar_siguiente_trofeo(sesion, r)
    while not podio(sesion, r).completo:
        mostrar_siguiente_puesto(sesion, r)
    avisos = paso_siguiente(sesion, r).avisos
    assert len(avisos) == 1 and "por entregar" in avisos[0]  # el podio ya está; faltan los trofeos

    total = len(ceremonia(sesion, r).entregas)
    entregar_siguiente_trofeo(sesion, r)
    c = ceremonia(sesion, r)
    assert c.reveladas == 1 and c.ultima == c.entregas[0]
    # Al jugador solo le salen los trofeos ya entregados.
    visibles = {g.jugador_id for g in c.entregas[0].ganadores}
    for j in (ana, bea):
        assert bool(c.de_jugador(j.id)) == (j.id in visibles)

    for _ in range(total - 1):
        entregar_siguiente_trofeo(sesion, r)
    assert ceremonia(sesion, r).completa
    assert paso_siguiente(sesion, r).avisos == []
    with pytest.raises(ErrorPartida, match="todos los trofeos"):
        entregar_siguiente_trofeo(sesion, r)
    avanzar(sesion, r)
    assert r.estado == Estado.FINALIZADO


def test_al_finalizar_se_ven_todos_los_trofeos(sesion, partida):
    r, *_ = partida
    revelar_todo(sesion, partida)
    avanzar(sesion, r)
    avanzar(sesion, r, forzar=True)
    assert ceremonia(sesion, r).completa
