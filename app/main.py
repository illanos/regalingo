"""Punto de entrada de la app web."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.bd import crear_motor, crear_tablas
from app.config import Ajustes, obtener_ajustes
from app.red import detectar_ip_local, url_publica

DIR_APP = Path(__file__).resolve().parent
plantillas = Jinja2Templates(directory=DIR_APP / "templates")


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

    @app.get("/", response_class=HTMLResponse)
    def inicio(request: Request):
        return plantillas.TemplateResponse(
            request,
            "inicio.html",
            {
                "url_publica": url_publica(ajustes),
                "sin_red": not ajustes.url_publica and detectar_ip_local() is None,
            },
        )

    @app.get("/salud")
    def salud():
        """Comprobación de que el servidor responde (útil también para Docker)."""
        return {"estado": "ok"}

    return app


app = crear_app()
