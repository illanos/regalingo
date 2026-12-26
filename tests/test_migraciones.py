"""Migraciones de la base de datos (Alembic)."""

import shutil
import sqlite3
import warnings

from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlmodel import Session, SQLModel, select

from app import bd
from app.bd import (
    CARPETA_MIGRACIONES,
    aplicar_migraciones,
    config_alembic,
    crear_motor,
    migrar,
    revision_actual,
    ultima_revision,
)
from app.inscripcion import anadir_regalos_admin, unir_jugador_movil
from app.modelos import Jugador, Regalingo, Regalo
from app.partida import crear_regalingo


def test_las_migraciones_dejan_la_base_igual_que_los_modelos(ajustes):
    """Si falla, has cambiado un modelo sin crear su migración: `uv run alembic revision --autogenerate -m "…"`."""
    motor = crear_motor(ajustes)
    migrar(motor)
    with motor.connect() as conexion, warnings.catch_warnings():
        warnings.simplefilter("ignore")  # Alembic avisa de que no compara el índice con lower(nombre)
        diferencias = compare_metadata(MigrationContext.configure(conexion), SQLModel.metadata)
    assert diferencias == []
    # Alembic no ve los índices con expresiones: si una migración recrea la tabla, se perderían.
    with motor.connect() as conexion:
        indices = conexion.exec_driver_sql("select name from sqlite_master where type = 'index'").scalars().all()
    assert "ux_jugador_nombre" in indices
    assert revision_actual(motor) == ultima_revision()
    motor.dispose()


def test_migrar_dos_veces_no_hace_nada(ajustes):
    motor = crear_motor(ajustes)
    migrar(motor)
    with Session(motor) as s:
        crear_regalingo(s, "Navidad")
    migrar(motor)
    with Session(motor) as s:
        assert [r.nombre for r in s.exec(select(Regalingo)).all()] == ["Navidad"]
    assert not (ajustes.carpeta_datos / "copias").exists()  # sin migraciones pendientes, sin copia
    motor.dispose()


def test_una_base_de_antes_de_las_migraciones_se_aparta(ajustes):
    motor = crear_motor(ajustes)
    SQLModel.metadata.create_all(motor)  # como la creaba la app antes de las migraciones
    with Session(motor) as s:
        crear_regalingo(s, "Antigua")
    motor.dispose()

    motor = crear_motor(ajustes)
    migrar(motor)
    antiguas = list(ajustes.carpeta_datos.glob("regalingo-antigua-*.db"))
    assert len(antiguas) == 1
    with sqlite3.connect(antiguas[0]) as vieja:
        assert vieja.execute("select nombre from regalingo").fetchall() == [("Antigua",)]
    assert revision_actual(motor) == ultima_revision()
    with Session(motor) as s:
        assert s.exec(select(Jugador)).all() == []
    motor.dispose()


def test_con_migraciones_pendientes_se_guarda_una_copia(ajustes, monkeypatch):
    motor = crear_motor(ajustes)
    migrar(motor)
    with Session(motor) as s:
        crear_regalingo(s, "Navidad")
    monkeypatch.setattr(bd, "ultima_revision", lambda: "una-mas-nueva")
    migrar(motor)
    copias = list((ajustes.carpeta_datos / "copias").glob("regalingo-*-antes-de-migrar-*.db"))
    assert len(copias) == 1
    with sqlite3.connect(copias[0]) as copia:
        assert copia.execute("select nombre from regalingo").fetchall() == [("Navidad",)]
    motor.dispose()


def test_recrear_una_tabla_no_borra_datos_en_cascada(ajustes, tmp_path):
    """Una migración futura que recrea la tabla regalingo (como hace SQLite al cambiar una columna)
    no debe borrar en cascada los jugadores, regalos ni votos que dependen de ella."""
    motor = crear_motor(ajustes)
    migrar(motor)
    with Session(motor) as s:
        r = crear_regalingo(s, "Navidad")
        for nombre in ("Ana", "Bea", "Carlos"):
            unir_jugador_movil(s, r, nombre)
        anadir_regalos_admin(s, r, [], 3, ajustes.carpeta_fotos, 20)

    carpeta = tmp_path / "migraciones"
    shutil.copytree(CARPETA_MIGRACIONES, carpeta, ignore=shutil.ignore_patterns("__pycache__"))
    (carpeta / "versions" / "9999_prueba.py").write_text(
        f'''
import sqlalchemy as sa
from alembic import op

revision = "9999"
down_revision = "{ultima_revision()}"


def upgrade():
    with op.batch_alter_table("regalingo", recreate="always") as batch_op:
        batch_op.add_column(sa.Column("nueva", sa.Integer(), nullable=True))
'''
    )
    config = config_alembic()
    config.set_main_option("script_location", str(carpeta))
    with motor.connect() as conexion:
        aplicar_migraciones(conexion, config)
        assert conexion.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1  # se vuelven a activar

    with Session(motor) as s:
        assert len(s.exec(select(Jugador)).all()) == 3
        assert len(s.exec(select(Regalo)).all()) == 3
    motor.dispose()
