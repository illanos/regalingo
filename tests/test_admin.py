"""Tests de las páginas de la Fase 2: inicio, panel del administrador, pantalla de juego y QR."""

from app.modelos import Estado, Jugador, Regalo, SubidoPor, TipoJugador

# --- Inicio ---


def test_inicio_en_el_portatil_permite_crear(cliente):
    r = cliente.get("/")
    assert "Nuevo regalingo" in r.text
    assert "Unirse a un regalingo" not in r.text


def test_inicio_en_el_movil_pide_el_codigo(movil):
    r = movil.get("/")
    assert "Unirse a un regalingo" in r.text
    assert "Nuevo regalingo" not in r.text


def test_la_lista_de_regalingos_solo_se_ve_en_el_portatil(cliente, movil, nuevo):
    r = nuevo("Navidad secreta")
    assert "Navidad secreta" in cliente.get("/").text
    pagina_movil = movil.get("/").text
    assert "Navidad secreta" not in pagina_movil
    assert r.admin_token not in pagina_movil


def test_desde_el_movil_no_se_pueden_crear_regalingos(movil):
    r = movil.post("/regalingos", data={"nombre": "Intruso"}, follow_redirects=False)
    assert r.status_code == 400
    assert "Solo se pueden crear regalingos desde el portátil" in r.text


def test_admin_solo_local_desactivado(ajustes, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import crear_app
    from tests.conftest import IP_MOVIL

    ajustes.admin_solo_local = False
    with TestClient(crear_app(ajustes), client=IP_MOVIL) as c:
        assert "Nuevo regalingo" in c.get("/").text


def test_crear_regalingo_lleva_al_panel(cliente):
    r = cliente.post("/regalingos", data={"nombre": "Navidad"})
    assert r.status_code == 200
    assert "Panel del administrador" in r.text


def test_crear_regalingo_sin_nombre(cliente):
    r = cliente.post("/regalingos", data={"nombre": "  "})
    assert r.status_code == 400
    assert "Ponle un nombre" in r.text


def test_unirse_con_codigo(movil, nuevo):
    r = nuevo()
    respuesta = movil.get("/unirse", params={"codigo": r.codigo.lower()}, follow_redirects=False)
    assert respuesta.headers["location"] == f"/r/{r.codigo}"


def test_unirse_con_codigo_que_no_existe(movil):
    r = movil.get("/unirse", params={"codigo": "XXXXXX"})
    assert r.status_code == 400
    assert "No hay ningún regalingo con ese código" in r.text


# --- Panel del administrador ---


def test_panel_con_token_que_no_existe(cliente):
    assert cliente.get("/admin/no-existe").status_code == 404


def test_panel_muestra_lo_que_falta_para_empezar(cliente, nuevo):
    r = nuevo()
    pagina = cliente.get(f"/admin/{r.admin_token}").text
    assert "Hacen falta al menos 3 jugadores" in pagina
    assert f"/r/{r.codigo}" in pagina
    assert f"/pantalla/{r.codigo}" in pagina


def test_avanzar_de_fase_desde_el_panel(cliente, nuevo, sesion):
    r = nuevo()
    for i in range(3):
        j = Jugador(regalingo_id=r.id, nombre=f"J{i}", tipo=TipoJugador.PAPEL)
        sesion.add(j)
        sesion.add(Regalo(regalingo_id=r.id, subido_por=SubidoPor.ADMIN))
    sesion.commit()

    respuesta = cliente.post(f"/admin/{r.admin_token}/avanzar", follow_redirects=False)
    assert respuesta.status_code == 303
    sesion.refresh(r)
    assert r.estado == Estado.VOTACION

    # Con votos pendientes, hace falta confirmar.
    respuesta = cliente.post(f"/admin/{r.admin_token}/avanzar")
    assert respuesta.status_code == 400
    assert "Confirma" in respuesta.text
    cliente.post(f"/admin/{r.admin_token}/avanzar", data={"forzar": "true"})
    sesion.refresh(r)
    assert r.estado == Estado.REVELACION


def test_avanzar_bloqueado_muestra_el_motivo(cliente, nuevo, sesion):
    r = nuevo()
    respuesta = cliente.post(f"/admin/{r.admin_token}/avanzar")
    assert respuesta.status_code == 400
    assert "Hacen falta al menos 3 jugadores" in respuesta.text
    sesion.refresh(r)
    assert r.estado == Estado.INSCRIPCION


def test_guardar_ajustes(cliente, nuevo, sesion):
    r = nuevo()
    datos = {"nombre": "Reyes", "top_n": 3, "puntos_acierto": 1, "puntos_dueno_max": 4}
    cliente.post(f"/admin/{r.admin_token}/ajustes", data=datos)
    sesion.refresh(r)
    assert (r.nombre, r.top_n, r.puntos_acierto, r.puntos_dueno_max) == ("Reyes", 3, 1, 4)


def test_premios_de_la_tombola_al_crear_y_en_los_ajustes(cliente, sesion):
    r = cliente.post("/regalingos", data={"nombre": "Reyes", "n_premios": "30"}, follow_redirects=False)
    token = r.headers["location"].removeprefix("/admin/")
    panel = cliente.get(f"/admin/{token}").text
    assert 'name="n_premios" min="0" value="30"' in panel
    datos = {"nombre": "Reyes", "top_n": 5, "puntos_acierto": 2, "puntos_dueno_max": 5,
             "n_premios": 12, "porcentaje_podio": 70}
    cliente.post(f"/admin/{token}/ajustes", data=datos)
    assert 'name="porcentaje_podio" min="0" max="100" value="70"' in cliente.get(f"/admin/{token}").text
    respuesta = cliente.post("/regalingos", data={"nombre": "Mal", "n_premios": "-3"})
    assert respuesta.status_code == 400


def test_ajustes_no_validos(cliente, nuevo, sesion):
    r = nuevo()
    datos = {"nombre": "Reyes", "top_n": 0, "puntos_acierto": 1, "puntos_dueno_max": 4}
    respuesta = cliente.post(f"/admin/{r.admin_token}/ajustes", data=datos)
    assert respuesta.status_code == 400
    sesion.refresh(r)
    assert r.nombre == "Navidad"


# --- Pantalla de juego y QR ---


def test_pantalla_de_juego_sin_controles(movil, nuevo):
    r = nuevo()
    pagina = movil.get(f"/pantalla/{r.codigo.lower()}").text
    assert f"/r/{r.codigo}/qr.png" in pagina
    assert "0 jugadores · 0 regalos" in pagina
    assert r.admin_token not in pagina
    assert "<form" not in pagina


def test_qr(movil, nuevo, ajustes):
    from io import BytesIO

    from PIL import Image

    r = nuevo()
    respuesta = movil.get(f"/r/{r.codigo}/qr.png")
    assert respuesta.headers["content-type"] == "image/png"
    assert Image.open(BytesIO(respuesta.content)).size[0] > 100


def test_qr_y_pantalla_de_codigo_que_no_existe(movil):
    assert movil.get("/pantalla/XXXXXX").status_code == 404
    assert movil.get("/r/XXXXXX/qr.png").status_code == 404
