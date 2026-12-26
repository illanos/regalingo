"""Tests de las páginas de la inscripción: el jugador en el móvil y el administrador."""

from sqlmodel import select

from app.modelos import Estado, Jugador, Regalo, SubidoPor, TipoJugador
from tests.utilidades import foto


def unirse(movil, regalingo, nombre="Ana"):
    return movil.post(f"/r/{regalingo.codigo}/unirse", data={"nombre": nombre})


# --- Jugador en el móvil ---


def test_sin_cookie_pide_el_nombre(movil, nuevo):
    r = nuevo()
    pagina = movil.get(f"/r/{r.codigo}").text
    assert "¿Cómo te llamas?" in pagina


def test_unirse_guarda_la_cookie_y_entra(movil, nuevo, sesion):
    r = nuevo()
    respuesta = unirse(movil, r)
    assert "Hola, Ana" in respuesta.text
    assert movil.cookies.get(f"rg_{r.codigo}")
    # Al volver más tarde, entra directamente.
    assert "Hola, Ana" in movil.get(f"/r/{r.codigo}").text
    assert sesion.exec(select(Jugador)).one().tipo == TipoJugador.MOVIL


def test_unirse_dos_veces_desde_el_mismo_movil_no_crea_otro_jugador(movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r, "Ana")
    unirse(movil, r, "Ana otra vez")
    assert len(sesion.exec(select(Jugador)).all()) == 1


def test_nombre_repetido_muestra_el_error(app, movil, nuevo):
    from fastapi.testclient import TestClient

    r = nuevo()
    unirse(movil, r, "Ana")
    with TestClient(app, client=("192.168.1.78", 50000)) as otro_movil:
        respuesta = unirse(otro_movil, r, "ANA")
    assert respuesta.status_code == 400
    assert "Ya hay alguien llamado" in respuesta.text
    assert 'value="ANA"' in respuesta.text


def test_inscripcion_cerrada(movil, nuevo, sesion):
    r = nuevo()
    r.estado = Estado.VOTACION
    sesion.commit()
    assert "La inscripción ya está cerrada" in movil.get(f"/r/{r.codigo}").text
    assert unirse(movil, r).status_code == 400


def test_jugador_borrado_vuelve_a_ver_el_formulario(movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    sesion.delete(sesion.exec(select(Jugador)).one())
    sesion.commit()
    assert "¿Cómo te llamas?" in movil.get(f"/r/{r.codigo}").text


def test_jugador_anade_su_regalo_con_foto(movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    respuesta = movil.post(
        f"/r/{r.codigo}/mi-regalo", files={"foto": ("regalo.jpg", foto(), "image/jpeg")}
    )
    assert "Tu regalo está añadido" in respuesta.text
    regalo = sesion.exec(select(Regalo)).one()
    assert regalo.subido_por == SubidoPor.JUGADOR and regalo.foto
    assert movil.get(f"/media/{regalo.miniatura}").headers["content-type"] == "image/jpeg"


def test_jugador_anade_su_regalo_sin_foto_y_lo_quita(movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    assert "Sin foto" in movil.post(f"/r/{r.codigo}/mi-regalo").text
    assert sesion.exec(select(Regalo)).one().foto is None
    assert "Añadir con foto" in movil.post(f"/r/{r.codigo}/mi-regalo/borrar").text
    assert sesion.exec(select(Regalo)).all() == []


def test_foto_no_valida_muestra_el_error(movil, nuevo, sesion):
    r = nuevo()
    unirse(movil, r)
    respuesta = movil.post(
        f"/r/{r.codigo}/mi-regalo", files={"foto": ("regalo.jpg", b"basura", "image/jpeg")}
    )
    assert respuesta.status_code == 400
    assert "no es una foto válida" in respuesta.text
    assert sesion.exec(select(Regalo)).all() == []


def test_sin_unirse_no_se_puede_anadir_regalo(movil, nuevo, sesion):
    r = nuevo()
    movil.post(f"/r/{r.codigo}/mi-regalo")
    assert sesion.exec(select(Regalo)).all() == []


def test_el_jugador_no_ve_quien_ha_anadido_los_regalos(app, movil, nuevo):
    from fastapi.testclient import TestClient

    r = nuevo()
    unirse(movil, r, "Ana")
    with TestClient(app, client=("192.168.1.78", 50000)) as otro:
        unirse(otro, r, "Bea")
        otro.post(f"/r/{r.codigo}/mi-regalo")
    pagina = movil.get(f"/r/{r.codigo}").text
    assert "2 jugadores · 1 regalo" in pagina
    assert "Tu regalo está añadido" not in pagina


# --- Administrador ---


def test_admin_da_de_alta_un_jugador_en_papel(cliente, nuevo, sesion):
    r = nuevo()
    pagina = cliente.post(f"/admin/{r.admin_token}/jugadores", data={"nombre": "Carlos"}).text
    assert "Carlos" in pagina and "(papel)" in pagina
    assert sesion.exec(select(Jugador)).one().tipo == TipoJugador.PAPEL


def test_admin_renombra_y_borra_jugadores(cliente, nuevo, sesion):
    r = nuevo()
    cliente.post(f"/admin/{r.admin_token}/jugadores", data={"nombre": "Carlos"})
    j = sesion.exec(select(Jugador)).one()
    cliente.post(f"/admin/{r.admin_token}/jugadores/{j.id}/renombrar", data={"nombre": "Carlos M."})
    sesion.refresh(j)
    assert j.nombre == "Carlos M."
    cliente.post(f"/admin/{r.admin_token}/jugadores/{j.id}/borrar")
    sesion.expire_all()
    assert sesion.exec(select(Jugador)).all() == []


def test_admin_sube_varias_fotos_y_regalos_sin_foto(cliente, nuevo, sesion):
    r = nuevo()
    archivos = [
        ("fotos", ("a.jpg", foto(), "image/jpeg")),
        ("fotos", ("b.png", foto("PNG"), "image/png")),
    ]
    pagina = cliente.post(f"/admin/{r.admin_token}/regalos", files=archivos, data={"sin_foto": "1"}).text
    assert "Regalos (3)" in pagina
    lista = sesion.exec(select(Regalo)).all()
    assert sorted(bool(g.foto) for g in lista) == [False, True, True]


def test_admin_sin_elegir_nada(cliente, nuevo):
    r = nuevo()
    respuesta = cliente.post(
        f"/admin/{r.admin_token}/regalos",
        files=[("fotos", ("", b"", "application/octet-stream"))],
        data={"sin_foto": "0"},
    )
    assert respuesta.status_code == 400
    assert "Elige alguna foto" in respuesta.text


def test_admin_borra_un_regalo(cliente, nuevo, sesion):
    r = nuevo()
    cliente.post(f"/admin/{r.admin_token}/regalos", data={"sin_foto": "1"})
    g = sesion.exec(select(Regalo)).one()
    cliente.post(f"/admin/{r.admin_token}/regalos/{g.id}/borrar")
    sesion.expire_all()
    assert sesion.exec(select(Regalo)).all() == []


def test_partida_completa_de_inscripcion(cliente, movil, nuevo, sesion):
    """Dos jugadores con móvil (uno añade su regalo) y uno en papel: se puede abrir la votación."""
    from fastapi.testclient import TestClient

    r = nuevo()
    unirse(movil, r, "Ana")
    movil.post(f"/r/{r.codigo}/mi-regalo")
    with TestClient(cliente.app, client=("192.168.1.78", 50000)) as otro:
        unirse(otro, r, "Bea")
    cliente.post(f"/admin/{r.admin_token}/jugadores", data={"nombre": "Carlos"})
    cliente.post(f"/admin/{r.admin_token}/regalos", data={"sin_foto": "2"})

    respuesta = cliente.post(f"/admin/{r.admin_token}/avanzar", follow_redirects=False)
    assert respuesta.status_code == 303
    sesion.refresh(r)
    assert r.estado == Estado.VOTACION
    assert "Has votado 0 de 2" in movil.get(f"/r/{r.codigo}").text


def test_los_avisos_puntuales_se_pueden_quitar_al_cambiar_la_partida(movil, nuevo):
    """refresco.js quita los avisos con data-aviso cuando cambia la partida (p. ej. de fase),
    para que «Puedes cambiar tus votos» no siga ahí en la entrega de premios."""
    r = nuevo()
    unirse(movil, r)
    pagina = movil.get(f"/r/{r.codigo}", params={"aviso": "¡Has votado todos los regalos!"}).text
    assert 'data-aviso>¡Has votado todos los regalos!</p>' in pagina
    assert "quitarAvisos" in movil.get("/static/js/refresco.js").text


def test_singular_y_plural():
    from app.web import cuantos

    assert [cuantos(0, "punto"), cuantos(1, "punto"), cuantos(2, "punto")] == ["0 puntos", "1 punto", "2 puntos"]
    assert [cuantos(1, "jugador"), cuantos(3, "jugador")] == ["1 jugador", "3 jugadores"]
