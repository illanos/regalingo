"""Punto de entrada de la app web."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.bd import crear_motor, crear_tablas
from app.config import Ajustes, obtener_ajustes
from app.rutas import admin, inicio, jugador, publico

DIR_APP = Path(__file__).resolve().parent


def crear_app(ajustes: Ajustes | None = None) -> FastAPI:
    """Crea la app. Los tests le pasan unos ajustes propios (p. ej. otra carpeta de datos)."""
    ajustes = ajustes or obtener_ajustes()
    motor = crear_motor(ajustes)

    @asynccontextmanager
    async def ciclo_de_vida(app: FastAPI):
        ajustes.carpeta_fotos.mkdir(parents=True, exist_ok=True)
        crear_tablas(motor)
        yield
        motor.dispose()

    app = FastAPI(title="Regalingo", lifespan=ciclo_de_vida)
    app.state.ajustes = ajustes
    app.state.motor = motor
    app.mount("/static", StaticFiles(directory=DIR_APP / "static"), name="static")
    ajustes.carpeta_fotos.mkdir(parents=True, exist_ok=True)
    app.mount("/media", StaticFiles(directory=ajustes.carpeta_fotos), name="media")
    app.include_router(inicio.router)
    app.include_router(admin.router)
    app.include_router(publico.router)
    app.include_router(jugador.router)

    @app.get("/salud")
    def salud():
        """Comprobación de que el servidor responde (útil también para Docker)."""
        return {"estado": "ok"}

    return app


app = crear_app()
