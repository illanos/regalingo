"""Conexión con la base de datos SQLite y migraciones."""

import logging
import shutil
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from fastapi import Request
from sqlalchemy import Connection, Engine, event, inspect
from sqlmodel import Session, create_engine

from app import modelos  # noqa: F401  (registra las tablas en SQLModel.metadata)
from app.config import Ajustes


def crear_motor(ajustes: Ajustes) -> Engine:
    ajustes.carpeta_datos.mkdir(parents=True, exist_ok=True)
    motor = create_engine(
        f"sqlite:///{ajustes.ruta_bd}",
        # FastAPI atiende peticiones en varios hilos.
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(motor, "connect")
    def _configurar_sqlite(conexion, _registro):
        cursor = conexion.cursor()
        # SQLite no comprueba las claves foráneas (ni borra en cascada) si no se le pide.
        cursor.execute("PRAGMA foreign_keys = ON")
        # WAL: los móviles pueden leer mientras otro escribe sin bloquearse.
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.close()

    return motor


CARPETA_MIGRACIONES = Path(__file__).resolve().parent.parent / "migraciones"

registro = logging.getLogger("uvicorn.error")


def config_alembic() -> Config:
    config = Config()
    config.set_main_option("script_location", str(CARPETA_MIGRACIONES))
    return config


def revision_actual(motor: Engine) -> str | None:
    with motor.connect() as conexion:
        return MigrationContext.configure(conexion).get_current_revision()


def ultima_revision() -> str | None:
    return ScriptDirectory.from_config(config_alembic()).get_current_head()


def _sello() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def copia_de_seguridad(motor: Engine, motivo: str) -> Path:
    """Copia la base de datos entera en data/copias/ (VACUUM INTO: coherente aunque haya WAL)."""
    ruta = Path(motor.url.database)
    carpeta = ruta.parent / "copias"
    carpeta.mkdir(exist_ok=True)
    destino = carpeta / f"{ruta.stem}-{_sello()}-{motivo}.db"
    with motor.connect() as conexion:
        conexion.exec_driver_sql("VACUUM INTO ?", (str(destino),))
    return destino


def _apartar(motor: Engine) -> Path:
    """Aparta la base de datos (y sus ficheros -wal y -shm) para empezar una nueva."""
    motor.dispose()
    ruta = Path(motor.url.database)
    destino = ruta.with_name(f"{ruta.stem}-antigua-{_sello()}{ruta.suffix}")
    shutil.move(ruta, destino)
    for extra in ("-wal", "-shm"):
        fichero = Path(str(ruta) + extra)
        if fichero.exists():
            shutil.move(fichero, Path(str(destino) + extra))
    return destino


def aplicar_migraciones(conexion: Connection, config: Config) -> None:
    """Aplica las migraciones pendientes con las claves foráneas desactivadas.

    Para cambiar una tabla, SQLite obliga a recrearla: con las claves foráneas
    activadas, borrar la tabla vieja borraría en cascada los datos que dependen
    de ella. Al terminar se comprueba que todas las claves siguen siendo válidas.
    """
    conexion.exec_driver_sql("PRAGMA foreign_keys = OFF")
    conexion.commit()
    try:
        with conexion.begin():
            config.attributes["conexion"] = conexion
            command.upgrade(config, "head")
        rotas = conexion.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
        if rotas:
            raise RuntimeError(f"La migración ha dejado claves foráneas rotas: {rotas[:5]}")
    finally:
        conexion.exec_driver_sql("PRAGMA foreign_keys = ON")
        conexion.commit()


def migrar(motor: Engine) -> None:
    """Deja la base de datos al día. Se llama al arrancar la app.

    - Base nueva: se crean las tablas.
    - Base de antes de las migraciones (sin versión): se aparta como
      «regalingo-antigua-<fecha>.db» y se empieza una nueva.
    - Con migraciones pendientes: antes se guarda una copia en data/copias/.
    """
    with motor.connect() as conexion:
        tablas = set(inspect(conexion).get_table_names())
    actual = revision_actual(motor)
    if tablas and actual is None:
        destino = _apartar(motor)
        registro.warning("La base de datos era de antes de las migraciones: la he apartado en %s", destino)
    elif actual is not None and actual != ultima_revision():
        destino = copia_de_seguridad(motor, f"antes-de-migrar-{actual}")
        registro.info("Copia de seguridad antes de migrar: %s", destino)
    with motor.connect() as conexion:
        aplicar_migraciones(conexion, config_alembic())


def obtener_sesion(request: Request) -> Iterator[Session]:
    """Dependencia de FastAPI: una sesión de base de datos por petición."""
    with Session(request.app.state.motor) as sesion:
        yield sesion
