"""Entorno de Alembic.

La app aplica las migraciones sola al arrancar (app/bd.py: migrar), pasando su
propia conexión. Desde la línea de órdenes (`uv run alembic ...`) se usa la base
de datos de la configuración de la app (REGALINGO_CARPETA_DATOS).
"""

from alembic import context
from sqlmodel import SQLModel

from app import modelos  # noqa: F401  (registra las tablas en SQLModel.metadata)
from app.bd import crear_motor
from app.config import Ajustes


def _configurar(conexion) -> None:
    context.configure(
        connection=conexion,
        target_metadata=SQLModel.metadata,
        # SQLite no sabe modificar columnas ni restricciones: Alembic recrea la tabla.
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


conexion = context.config.attributes.get("conexion")
if conexion is not None:
    # Desde la app, que ya ha desactivado las claves foráneas (ver app/bd.py: aplicar_migraciones).
    _configurar(conexion)
else:
    motor = crear_motor(Ajustes())
    with motor.connect() as conexion:
        # Igual que la app: al recrear una tabla, las claves foráneas borrarían datos en cascada.
        conexion.exec_driver_sql("PRAGMA foreign_keys = OFF")
        conexion.commit()
        _configurar(conexion)
        conexion.commit()
    motor.dispose()
