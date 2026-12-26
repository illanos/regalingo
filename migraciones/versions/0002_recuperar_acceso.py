"""Recuperar acceso: enlace de un solo uso para entrar desde otro navegador.

Revisión: 0002
Anterior: 0001
Creada: 2026-12-26 09:12:04.351394
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op


revision: str = '0002'
down_revision: str | None = '0001'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table('jugador', schema=None) as batch_op:
        batch_op.add_column(sa.Column('token_recuperacion', sqlmodel.sql.sqltypes.AutoString(), nullable=True))
        batch_op.create_index(batch_op.f('ix_jugador_token_recuperacion'), ['token_recuperacion'], unique=True)



def downgrade() -> None:
    with op.batch_alter_table('jugador', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_jugador_token_recuperacion'))
        batch_op.drop_column('token_recuperacion')

