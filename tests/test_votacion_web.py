"""Tests de las páginas de la votación: el jugador en el móvil, el panel y la pantalla de juego."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

from app.modelos import Jugador, Regalo, Voto


def unirse(cliente, regalingo, nombre):
    cliente.post(f"/r/{regalingo.codigo}/unirse", data={"nombre": nombre})


@pytest.fixture
def votacion(app, cliente, movil, nuevo, sesion):
    """Ana (móvil, añade su regalo), Bea (otro móvil) y Carlos (papel), con la votación abierta."""
    r = nuevo()
    unirse(movil, r, "Ana")
    movil.post(f"/r/{r.codigo}/mi-regalo")
    otro = TestClient(app, client=("192.168.1.78", 50000))
    otro.__enter__()
    unirse(otro, r, "Bea")
    cliente.post(f"/admin/{r.admin_token}/jugadores", data={"nombre": "Carlos"})
    cliente.post(f"/admin/{r.admin_token}/regalos", data={"sin_foto": "2"})
    assert cliente.post(f"/admin/{r.admin_token}/avanzar", follow_redirects=False).status_code == 303
    sesion.refresh(r)
    jugadores = {j.nombre: j for j in sesion.exec(select(Jugador))}
    regalos = sesion.exec(select(Regalo)).all()
    suyo = next(g for g in regalos if g.propietario_id == jugadores["Ana"].id)
    yield r, otro, jugadores, regalos, suyo
    otro.__exit__(None, None, None)


def test_resumen_de_votos_en_el_movil(movil, votacion):
    r, _, _, _, suyo = votacion
    pagina = movil.get(f"/r/{r.codigo}").text
    assert "Has votado 0 de 2" in pagina
    assert "Empezar a votar" in pagina
    assert f"/regalo/{suyo.numero}" not in pagina


def test_votar_un_regalo_lleva_al_siguiente(votacion):
    r, bea, jugadores, _, _ = votacion
    respuesta = bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Ana"].id})
    assert respuesta.url.path == f"/r/{r.codigo}/regalo/2"
    pagina = bea.get(f"/r/{r.codigo}/regalo/1").text
    assert 'aria-pressed="true"' in pagina and "Ana" in pagina


def test_la_pagina_del_regalo_avisa_de_los_nombres_usados(votacion):
    r, bea, jugadores, _, _ = votacion
    bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Ana"].id})
    assert "en el regalo 1" in bea.get(f"/r/{r.codigo}/regalo/2").text


def test_mover_un_nombre_avisa_del_regalo_que_queda_sin_votar(votacion):
    r, bea, jugadores, _, _ = votacion
    bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Ana"].id})
    respuesta = bea.post(f"/r/{r.codigo}/regalo/2", data={"eleccion": jugadores["Ana"].id})
    assert "Has movido a Ana del regalo 1" in respuesta.text


def test_votar_todos_vuelve_al_resumen(votacion, sesion):
    r, bea, jugadores, _, _ = votacion
    bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Ana"].id})
    bea.post(f"/r/{r.codigo}/regalo/2", data={"eleccion": jugadores["Carlos"].id})
    respuesta = bea.post(f"/r/{r.codigo}/regalo/3", data={"eleccion": "mio"})
    assert respuesta.url.path == f"/r/{r.codigo}"
    assert "Has votado todos los regalos" in respuesta.text
    assert len(sesion.exec(select(Voto)).all()) == 3


def test_el_boton_es_el_mio_sale_en_todos_los_regalos(votacion):
    r, bea, _, regalos, _ = votacion
    for g in regalos:
        assert "Es el mío" in bea.get(f"/r/{r.codigo}/regalo/{g.numero}").text


def test_quien_anadio_su_regalo_no_ve_es_el_mio_ni_su_regalo(movil, votacion):
    r, _, _, regalos, suyo = votacion
    otro = next(g for g in regalos if g.id != suyo.id)
    assert "Es el mío" not in movil.get(f"/r/{r.codigo}/regalo/{otro.numero}").text
    assert movil.get(f"/r/{r.codigo}/regalo/{suyo.numero}").url.path == f"/r/{r.codigo}"


def test_votar_con_la_votacion_cerrada(votacion, cliente, sesion):
    r, bea, jugadores, _, _ = votacion
    cliente.post(f"/admin/{r.admin_token}/avanzar", data={"forzar": "true"})
    respuesta = bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Ana"].id})
    assert "La votación está cerrada" in respuesta.text
    assert sesion.exec(select(Voto)).all() == []


# --- Panel del administrador ---


def test_control_de_votos_sin_ver_a_quien_se_ha_votado(cliente, votacion):
    r, bea, jugadores, _, _ = votacion
    bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Carlos"].id})
    pagina = cliente.get(f"/admin/{r.admin_token}").text
    assert "Control de votos" in pagina
    assert "Introducir votos" in pagina  # Carlos, en papel
    assert "Rellenar los que faltan" in pagina
    tabla = pagina[pagina.index("control-votos") :]
    assert tabla.count("✓") >= 2  # el voto de Bea y el regalo de Ana


def test_introducir_votos_en_papel(cliente, votacion, sesion):
    r, _, jugadores, regalos, _ = votacion
    carlos = jugadores["Carlos"]
    pagina = cliente.get(f"/admin/{r.admin_token}/votos/{carlos.id}").text
    assert pagina.count("<select") == 3
    datos = {
        f"regalo_{regalos[0].id}": str(jugadores["Ana"].id),
        f"regalo_{regalos[1].id}": str(jugadores["Bea"].id),
        f"regalo_{regalos[2].id}": "mio",
    }
    respuesta = cliente.post(f"/admin/{r.admin_token}/votos/{carlos.id}", data=datos, follow_redirects=False)
    assert respuesta.status_code == 303
    votos = sesion.exec(select(Voto).where(Voto.votante_id == carlos.id)).all()
    assert len(votos) == 3 and all(v.introducido_por_admin for v in votos)
    # Al volver a abrirlo, se ven sus votos para poder corregirlos.
    assert cliente.get(f"/admin/{r.admin_token}/votos/{carlos.id}").text.count("selected") == 3


def test_votos_en_papel_repetidos_conservan_lo_elegido(cliente, votacion):
    r, _, jugadores, regalos, _ = votacion
    carlos, ana = jugadores["Carlos"], jugadores["Ana"]
    datos = {f"regalo_{regalos[0].id}": str(ana.id), f"regalo_{regalos[1].id}": str(ana.id)}
    respuesta = cliente.post(f"/admin/{r.admin_token}/votos/{carlos.id}", data=datos)
    assert respuesta.status_code == 400
    assert "Ana está en varios regalos" in respuesta.text
    assert respuesta.text.count("selected") == 2


def test_rellenar_solo_muestra_lo_que_falta_al_jugador_con_movil(cliente, votacion):
    r, bea, jugadores, _, _ = votacion
    bea.post(f"/r/{r.codigo}/regalo/1", data={"eleccion": jugadores["Carlos"].id})
    pagina = cliente.get(f"/admin/{r.admin_token}/votos/{jugadores['Bea'].id}").text
    assert pagina.count("<select") == 2
    assert "Regalo 1" not in pagina
    assert ">Carlos<" not in pagina  # nombre ya usado: no sale, pero no se dice dónde


# --- Pantalla de juego ---


def test_pantalla_muestra_los_regalos_y_quien_ha_terminado(movil, votacion):
    r, bea, jugadores, _, _ = votacion
    for numero, eleccion in [(1, jugadores["Ana"].id), (2, jugadores["Carlos"].id), (3, "mio")]:
        bea.post(f"/r/{r.codigo}/regalo/{numero}", data={"eleccion": eleccion})
    pagina = movil.get(f"/pantalla/{r.codigo}").text
    assert "Han terminado 1 de 3" in pagina
    assert "✓ Bea" in pagina
    assert all(f">{n}<" in pagina for n in (1, 2, 3))
