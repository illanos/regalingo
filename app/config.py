"""Configuración de la app.

Todo se puede cambiar con variables de entorno con el prefijo ``REGALINGO_``
o con un fichero ``.env`` en la raíz del proyecto (ver ``.env.example``).
Así la misma app funciona en el portátil, en otro ordenador o en Docker
sin tocar el código.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent


class Ajustes(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="REGALINGO_",
        env_file=RAIZ_PROYECTO / ".env",
        extra="ignore",
    )

    # Dirección en la que escucha el servidor. 0.0.0.0 = todas las redes,
    # necesario para que los móviles de la Wi-Fi puedan conectarse.
    host: str = "0.0.0.0"
    puerto: int = 8000

    # Carpeta con todo lo que hay que conservar: la base de datos y las fotos.
    # Para hacer copia de seguridad o llevarse las partidas, basta con copiarla.
    carpeta_datos: Path = RAIZ_PROYECTO / "data"

    # Dirección a la que apuntan el QR y los enlaces que se dan a los jugadores,
    # por ejemplo "http://192.168.1.150:8000". Si se deja vacía, se usa la IP
    # del portátil en la red local, detectada automáticamente. Hay que ponerla
    # a mano en Docker o en un servidor web, donde la detección no sirve.
    url_publica: str | None = None

    # Crear regalingos y ver la lista de los guardados solo desde el propio
    # portátil. Hay que desactivarlo en Docker o en un servidor web, donde
    # las peticiones no llegan desde localhost.
    admin_solo_local: bool = True

    # Tamaño máximo de cada foto que se sube, en megas.
    tamano_max_foto_mb: int = 20

    @property
    def ruta_bd(self) -> Path:
        return self.carpeta_datos / "regalingo.db"

    @property
    def carpeta_fotos(self) -> Path:
        return self.carpeta_datos / "uploads"


@lru_cache
def obtener_ajustes() -> Ajustes:
    return Ajustes()
