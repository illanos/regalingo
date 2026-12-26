"""Modelos de la base de datos.

Las reglas del juego que se pueden comprobar con una sola fila o un índice
están también en la base de datos (restricciones), para que ningún error del
código pueda dejar datos imposibles. El resto se valida en la lógica de la app.
"""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import CheckConstraint, Index, UniqueConstraint, text
from sqlmodel import Field, SQLModel

# Nombres fijos para las restricciones: SQLite no puede modificar una tabla en su sitio y las
# migraciones (Alembic, en modo «batch») la recrean; para quitar o cambiar una restricción
# tienen que poder encontrarla por su nombre.
SQLModel.metadata.naming_convention = {
    "ix": "ix_%(column_0_label)s",  # la de SQLAlchemy por defecto
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def ahora() -> datetime:
    return datetime.now(UTC)


class Estado(StrEnum):
    """Fases de la partida, en orden. Las cambia el administrador."""

    INSCRIPCION = "inscripcion"
    VOTACION = "votacion"
    REVELACION = "revelacion"
    PREMIOS = "premios"
    FINALIZADO = "finalizado"


class TipoJugador(StrEnum):
    MOVIL = "movil"  # se une con el QR y juega desde el móvil
    PAPEL = "papel"  # lo da de alta el administrador; vota en papel


class SubidoPor(StrEnum):
    ADMIN = "admin"  # no se sabe de quién es hasta la revelación
    JUGADOR = "jugador"  # lo añadió su dueño: queda identificado en secreto


class Regalingo(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    nombre: str
    codigo: str = Field(unique=True, index=True)  # corto, va en la URL para unirse
    admin_token: str = Field(unique=True, index=True)  # va en el enlace secreto del administrador
    estado: Estado = Field(default=Estado.INSCRIPCION)
    regalo_revelando_id: int | None = Field(
        default=None, foreign_key="regalo.id", ondelete="SET NULL"
    )
    top_n: int = Field(default=5, ge=1)  # cuántos salen en el podio
    puestos_revelados: int = 0  # cuántos puestos del podio se han mostrado ya (del último al 1.º)
    trofeos_revelados: int = 0  # cuántos trofeos se han entregado ya en la ceremonia
    puntos_acierto: int = Field(default=2, ge=0)  # para cada jugador que acierta un regalo
    puntos_dueno_max: int = Field(default=5, ge=0)  # para el dueño si solo lo acierta uno
    n_premios: int = Field(default=0, ge=0)  # premios físicos de la tómbola (0 = sin tómbola)
    porcentaje_podio: int = Field(default=60, ge=0, le=100)  # parte de los premios para el podio
    tombola_empezada: bool = False  # el administrador ha empezado a llamar a los jugadores
    # Al final, el resumen de qué jugador se está enseñando en la pantalla de juego (pase de resúmenes).
    resumen_en_pantalla: int | None = Field(default=None, foreign_key="jugador.id", ondelete="SET NULL")
    creado_en: datetime = Field(default_factory=ahora)


class Jugador(SQLModel, table=True):
    __table_args__ = (
        # Nombre único dentro del regalingo, sin distinguir mayúsculas: "Ana" = "ana".
        Index("ux_jugador_nombre", "regalingo_id", text("lower(nombre)"), unique=True),
    )

    id: int | None = Field(default=None, primary_key=True)
    regalingo_id: int = Field(foreign_key="regalingo.id", ondelete="CASCADE", index=True)
    nombre: str
    tipo: TipoJugador = Field(default=TipoJugador.MOVIL)
    token: str | None = Field(default=None, unique=True, index=True)  # cookie; nulo en los de papel
    # Enlace de un solo uso que el administrador da para recuperar el acceso desde otro navegador.
    token_recuperacion: str | None = Field(default=None, unique=True, index=True)
    cambios_voto: int = 0  # veces que ha cambiado un voto desde el móvil (trofeo Veleta)
    unido_en: datetime = Field(default_factory=ahora)


class Regalo(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("regalingo_id", "numero"),
        UniqueConstraint("regalingo_id", "propietario_id"),  # un regalo por jugador
    )

    id: int | None = Field(default=None, primary_key=True)
    regalingo_id: int = Field(foreign_key="regalingo.id", ondelete="CASCADE", index=True)
    # Nulo durante la inscripción; al abrir la votación se asigna al azar (1..X).
    numero: int | None = Field(default=None, ge=1)
    foto: str | None = None  # ruta dentro de la carpeta de fotos; la foto es opcional
    miniatura: str | None = None
    subido_por: SubidoPor
    # Nulo hasta que se identifica. Secreto hasta la revelación.
    propietario_id: int | None = Field(default=None, foreign_key="jugador.id", ondelete="SET NULL")
    revelado: bool = False
    creado_en: datetime = Field(default_factory=ahora)


class Voto(SQLModel, table=True):
    __table_args__ = (
        UniqueConstraint("votante_id", "regalo_id"),  # un voto por regalo
        UniqueConstraint("votante_id", "votado_id"),  # cada nombre una sola vez
        # Como mucho un "Es el mío" por jugador.
        Index("ux_voto_es_mio", "votante_id", unique=True, sqlite_where=text("es_mio = 1")),
        # O es un "Es el mío" (sin nombre), o es un voto a otro jugador.
        CheckConstraint(
            "(es_mio = 1 AND votado_id IS NULL) OR (es_mio = 0 AND votado_id IS NOT NULL)",
            name="ck_voto_es_mio_o_nombre",
        ),
        CheckConstraint("votado_id IS NULL OR votado_id != votante_id", name="ck_voto_no_a_si_mismo"),
    )

    id: int | None = Field(default=None, primary_key=True)
    regalingo_id: int = Field(foreign_key="regalingo.id", ondelete="CASCADE", index=True)
    votante_id: int = Field(foreign_key="jugador.id", ondelete="CASCADE", index=True)
    regalo_id: int = Field(foreign_key="regalo.id", ondelete="CASCADE", index=True)
    votado_id: int | None = Field(default=None, foreign_key="jugador.id", ondelete="CASCADE")
    es_mio: bool = False
    introducido_por_admin: bool = False  # votos en papel o rellenados por el administrador
    actualizado_en: datetime = Field(default_factory=ahora)


class Trofeo(SQLModel, table=True):
    """Un trofeo especial ganado por un jugador. Se calculan al empezar la fase de premios."""

    id: int | None = Field(default=None, primary_key=True)
    regalingo_id: int = Field(foreign_key="regalingo.id", ondelete="CASCADE", index=True)
    clave: str  # clave del trofeo en el catálogo (app/trofeos.py)
    jugador_id: int = Field(foreign_key="jugador.id", ondelete="CASCADE")
    detalle: str = ""  # por qué lo ha ganado, p. ej. «Fue el único que acertó el regalo 3»
    orden: int = 0  # orden de entrega en la ceremonia (los que comparten trofeo, el mismo)


class Reparto(SQLModel, table=True):
    """Premios de la tómbola que le tocan a un jugador. Se calcula al empezar la fase de premios."""

    __table_args__ = (UniqueConstraint("regalingo_id", "jugador_id"),)

    id: int | None = Field(default=None, primary_key=True)
    regalingo_id: int = Field(foreign_key="regalingo.id", ondelete="CASCADE", index=True)
    jugador_id: int = Field(foreign_key="jugador.id", ondelete="CASCADE")
    premios_podio: int = Field(default=0, ge=0)
    premios_trofeos: int = Field(default=0, ge=0)
    orden: int = 0  # turno en la tómbola
    sacados: int = Field(default=0, ge=0)  # premios que ya ha sacado de la bolsa
