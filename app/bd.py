"""Conexión con la base de datos SQLite."""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, event
from sqlmodel import Session, SQLModel, create_engine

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


def crear_tablas(motor: Engine) -> None:
    """Crea las tablas que no existan. No modifica tablas ya creadas."""
    SQLModel.metadata.create_all(motor)


def obtener_sesion(request: Request) -> Iterator[Session]:
    """Dependencia de FastAPI: una sesión de base de datos por petición."""
    with Session(request.app.state.motor) as sesion:
        yield sesion
