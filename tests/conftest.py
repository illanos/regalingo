import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.config import Ajustes
from app.main import crear_app
from app.modelos import Regalingo

IP_PORTATIL = ("127.0.0.1", 50000)
IP_MOVIL = ("192.168.1.77", 50000)


@pytest.fixture
def ajustes(tmp_path):
    """Ajustes de prueba: cada test usa su propia carpeta de datos temporal."""
    return Ajustes(_env_file=None, carpeta_datos=tmp_path / "data")


@pytest.fixture
def app(ajustes):
    return crear_app(ajustes)


@pytest.fixture
def cliente(app):
    """Navegador del propio portátil."""
    with TestClient(app, client=IP_PORTATIL) as c:
        yield c


@pytest.fixture
def movil(app, cliente):
    """Navegador de un móvil en la Wi-Fi (comparte la app con `cliente`)."""
    with TestClient(app, client=IP_MOVIL) as c:
        yield c


@pytest.fixture
def sesion(app, cliente):
    """Sesión de base de datos de la app arrancada."""
    with Session(app.state.motor) as s:
        yield s


@pytest.fixture
def nuevo(cliente, sesion):
    """Crea un regalingo desde el portátil, como lo haría el administrador."""

    def crear(nombre="Navidad") -> Regalingo:
        r = cliente.post("/regalingos", data={"nombre": nombre}, follow_redirects=False)
        assert r.status_code == 303
        token = r.headers["location"].removeprefix("/admin/")
        return sesion.exec(select(Regalingo).where(Regalingo.admin_token == token)).one()

    return crear
