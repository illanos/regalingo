"""Recuperar el acceso de un jugador que cambia de móvil o de navegador, o borra las cookies."""

import pytest
from fastapi.testclient import TestClient
from sqlmodel import select

from app.inscripcion import (
    alta_jugador_papel,
    crear_enlace_recuperacion,
    jugador_por_token,
    recuperar_acceso,
    unir_jugador_movil,
)
from app.modelos import Estado, Jugador
from app.partida import ErrorPartida, crear_regalingo


def unirse(movil, regalingo, nombre="Ana"):
    return movil.post(f"/r/{regalingo.codigo}/unirse", data={"nombre": nombre})


def jugador(sesion, nombre="Ana") -> Jugador:
    sesion.expire_all()
    return sesion.exec(select(Jugador).where(Jugador.nombre == nombre)).one()


def generar_qr(cliente, sesion, regalingo, j):
    """El administrador pide el QR de acceso de un jugador. Devuelve el enlace."""
    respuesta = cliente.post(f"/admin/{regalingo.admin_token}/acceso", data={"jugador_id": j.id})
    assert respuesta.url.path == f"/admin/{regalingo.admin_token}/acceso/{j.id}"
    enlace = f"/r/{regalingo.codigo}/entrar/{jugador(sesion, j.nombre).token_recuperacion}"
    assert enlace in respuesta.text  # el enlace completo que se puede mandar
    return enlace


@pytest.fixture
def movil_nuevo(app):
    """El móvil o navegador nuevo del jugador, sin su cookie."""
    with TestClient(app, client=("192.168.1.90", 50000)) as c:
        yield c


# --- Lógica ---


def test_el_enlace_sirve_una_sola_vez_y_cambia_el_token(sesion):
    r = crear_regalingo(sesion, "Navidad")
    ana = unir_jugador_movil(sesion, r, "Ana")
    token_viejo = ana.token
    enlace = crear_enlace_recuperacion(sesion, r, ana.id).token_recuperacion

    recuperada = recuperar_acceso(sesion, r, enlace)
    assert recuperada.id == ana.id
    assert recuperada.token != token_viejo
    assert recuperada.token_recuperacion is None
    assert jugador_por_token(sesion, r, token_viejo) is None  # el navegador viejo pierde el acceso
    with pytest.raises(ErrorPartida, match="ya se ha usado"):
        recuperar_acceso(sesion, r, enlace)


def test_un_enlace_nuevo_anula_el_anterior(sesion):
    r = crear_regalingo(sesion, "Navidad")
    ana = unir_jugador_movil(sesion, r, "Ana")
    primero = crear_enlace_recuperacion(sesion, r, ana.id).token_recuperacion
    segundo = crear_enlace_recuperacion(sesion, r, ana.id).token_recuperacion
    with pytest.raises(ErrorPartida):
        recuperar_acceso(sesion, r, primero)
    assert recuperar_acceso(sesion, r, segundo).id == ana.id


def test_el_enlace_solo_vale_en_su_regalingo(sesion):
    r = crear_regalingo(sesion, "Navidad")
    otro = crear_regalingo(sesion, "Reyes")
    ana = unir_jugador_movil(sesion, r, "Ana")
    enlace = crear_enlace_recuperacion(sesion, r, ana.id).token_recuperacion
    with pytest.raises(ErrorPartida):
        recuperar_acceso(sesion, otro, enlace)
    with pytest.raises(ErrorPartida):
        crear_enlace_recuperacion(sesion, otro, ana.id)


def test_los_jugadores_en_papel_no_tienen_qr(sesion):
    r = crear_regalingo(sesion, "Navidad")
    pepe = alta_jugador_papel(sesion, r, "Pepe")
    with pytest.raises(ErrorPartida, match="papel"):
        crear_enlace_recuperacion(sesion, r, pepe.id)


# --- Páginas ---


def test_recuperar_el_acceso_desde_otro_movil(cliente, movil, movil_nuevo, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    enlace = generar_qr(cliente, sesion, r, jugador(sesion))
    assert cliente.get(f"/admin/{r.admin_token}/acceso/{jugador(sesion).id}/qr.png").headers[
        "content-type"
    ] == "image/png"

    # Abrir el enlace no lo gasta (las vistas previas de WhatsApp lo abren): pide confirmar.
    pagina = movil_nuevo.get(enlace)
    assert "¿Eres Ana?" in pagina.text
    assert jugador(sesion).token_recuperacion

    respuesta = movil_nuevo.post(enlace)
    assert "¡Hola, Ana! Ya puedes seguir jugando desde aquí." in respuesta.text
    assert "Hola, Ana" in movil_nuevo.get(f"/r/{r.codigo}").text
    # El móvil viejo ha perdido el acceso y el enlace ya no sirve.
    assert "¿Cómo te llamas?" in movil.get(f"/r/{r.codigo}").text
    assert "ya se ha usado" in movil_nuevo.get(enlace).text
    # La página del administrador avisa de que ya ha entrado.
    assert "ya ha entrado" in cliente.get(f"/admin/{r.admin_token}/acceso/{jugador(sesion).id}").text


def test_recuperar_el_acceso_con_la_partida_empezada(cliente, movil, movil_nuevo, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    r.estado = Estado.VOTACION
    sesion.commit()
    enlace = generar_qr(cliente, sesion, r, jugador(sesion))
    movil_nuevo.post(enlace)
    pagina = movil_nuevo.get(f"/r/{r.codigo}").text
    assert "La inscripción ya está cerrada" not in pagina
    assert "Ana" in pagina


def test_un_enlace_usado_lleva_al_regalingo_con_un_aviso(cliente, movil, movil_nuevo, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    enlace = generar_qr(cliente, sesion, r, jugador(sesion))
    movil_nuevo.post(enlace)
    assert movil.get(enlace).status_code == 404
    respuesta = movil.post(enlace)
    assert "Pide otro al administrador" in respuesta.text


def test_avisa_si_en_ese_navegador_ya_hay_otro_jugador(cliente, movil, movil_nuevo, nuevo, sesion):
    r = nuevo()
    unirse(movil, r, "Ana")
    unirse(movil_nuevo, r, "Bea")
    enlace = generar_qr(cliente, sesion, r, jugador(sesion, "Ana"))
    assert "ya has entrado como <strong>Bea</strong>" in movil_nuevo.get(enlace).text


def test_el_panel_ofrece_el_qr_solo_para_los_del_movil(cliente, movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    cliente.post(f"/admin/{r.admin_token}/jugadores", data={"nombre": "Pepe"})
    panel = cliente.get(f"/admin/{r.admin_token}").text
    assert '<option value="%d">Ana</option>' % jugador(sesion).id in panel
    assert "Pepe</option>" not in panel
    respuesta = cliente.post(f"/admin/{r.admin_token}/acceso", data={"jugador_id": jugador(sesion, "Pepe").id})
    assert respuesta.status_code == 400
    assert "juega en papel" in respuesta.text


def test_el_qr_es_solo_para_el_administrador(movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    ana = jugador(sesion)
    assert movil.post("/admin/MAL/acceso", data={"jugador_id": ana.id}).status_code == 404
    assert jugador(sesion).token_recuperacion is None
