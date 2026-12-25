from fastapi.testclient import TestClient

from app.config import Ajustes
from app.main import crear_app
from app.red import detectar_ip_local, url_publica
from tests.conftest import IP_PORTATIL


def test_inicio_responde(cliente):
    r = cliente.get("/")
    assert r.status_code == 200
    assert "Regalingo" in r.text


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_css_servido_en_local(cliente):
    """Pico.css se sirve desde el portátil: la partida funciona sin internet."""
    r = cliente.get("/static/css/pico.min.css")
    assert r.status_code == 200
    assert "Pico CSS" in r.text


def test_crea_carpeta_de_datos(ajustes, cliente):
    assert ajustes.carpeta_fotos.is_dir()


def test_url_publica_configurada_a_mano(tmp_path):
    ajustes = Ajustes(
        _env_file=None, carpeta_datos=tmp_path / "data", url_publica="http://regalingo.local:9000/"
    )
    assert url_publica(ajustes) == "http://regalingo.local:9000"
    with TestClient(crear_app(ajustes), client=IP_PORTATIL) as c:
        assert "http://regalingo.local:9000" in c.get("/").text


def test_url_publica_detectada_usa_el_puerto(monkeypatch):
    monkeypatch.setattr("app.red.detectar_ip_local", lambda: "192.168.1.50")
    ajustes = Ajustes(_env_file=None, puerto=8123)
    assert url_publica(ajustes) == "http://192.168.1.50:8123"


def test_detectar_ip_local_nunca_devuelve_loopback():
    ip = detectar_ip_local()
    assert ip is None or not ip.startswith("127.")
