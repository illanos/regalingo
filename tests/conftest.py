import pytest
from fastapi.testclient import TestClient

from app.config import Ajustes
from app.main import crear_app


@pytest.fixture
def ajustes(tmp_path):
    """Ajustes de prueba: cada test usa su propia carpeta de datos temporal."""
    return Ajustes(_env_file=None, carpeta_datos=tmp_path / "data")


@pytest.fixture
def cliente(ajustes):
    with TestClient(crear_app(ajustes)) as c:
        yield c
