"""Esquema inicial: las tablas tal como estaban al empezar a usar migraciones.

Revisión: 0001
Anterior: 
Creada: 2026-12-26 09:06:21.787242
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op


revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('jugador',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('regalingo_id', sa.Integer(), nullable=False),
    sa.Column('nombre', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('tipo', sa.Enum('MOVIL', 'PAPEL', name='tipojugador'), nullable=False),
    sa.Column('token', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('cambios_voto', sa.Integer(), nullable=False),
    sa.Column('unido_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['regalingo_id'], ['regalingo.id'], name=op.f('fk_jugador_regalingo_id_regalingo'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_jugador'))
    )
    with op.batch_alter_table('jugador', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_jugador_regalingo_id'), ['regalingo_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_jugador_token'), ['token'], unique=True)
        # Nombre único dentro del regalingo sin distinguir mayúsculas. Alembic no genera solo los
        # índices con expresiones en SQLite (no sabe leerlos para compararlos): va a mano.
        batch_op.create_index('ux_jugador_nombre', ['regalingo_id', sa.text('lower(nombre)')], unique=True)

    op.create_table('regalingo',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('nombre', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('codigo', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('admin_token', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('estado', sa.Enum('INSCRIPCION', 'VOTACION', 'REVELACION', 'PREMIOS', 'FINALIZADO', name='estado'), nullable=False),
    sa.Column('regalo_revelando_id', sa.Integer(), nullable=True),
    sa.Column('top_n', sa.Integer(), nullable=False),
    sa.Column('puestos_revelados', sa.Integer(), nullable=False),
    sa.Column('trofeos_revelados', sa.Integer(), nullable=False),
    sa.Column('puntos_acierto', sa.Integer(), nullable=False),
    sa.Column('puntos_dueno_max', sa.Integer(), nullable=False),
    sa.Column('n_premios', sa.Integer(), nullable=False),
    sa.Column('porcentaje_podio', sa.Integer(), nullable=False),
    sa.Column('tombola_empezada', sa.Boolean(), nullable=False),
    sa.Column('resumen_en_pantalla', sa.Integer(), nullable=True),
    sa.Column('creado_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['regalo_revelando_id'], ['regalo.id'], name=op.f('fk_regalingo_regalo_revelando_id_regalo'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['resumen_en_pantalla'], ['jugador.id'], name=op.f('fk_regalingo_resumen_en_pantalla_jugador'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_regalingo'))
    )
    with op.batch_alter_table('regalingo', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_regalingo_admin_token'), ['admin_token'], unique=True)
        batch_op.create_index(batch_op.f('ix_regalingo_codigo'), ['codigo'], unique=True)

    op.create_table('regalo',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('regalingo_id', sa.Integer(), nullable=False),
    sa.Column('numero', sa.Integer(), nullable=True),
    sa.Column('foto', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('miniatura', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('subido_por', sa.Enum('ADMIN', 'JUGADOR', name='subidopor'), nullable=False),
    sa.Column('propietario_id', sa.Integer(), nullable=True),
    sa.Column('revelado', sa.Boolean(), nullable=False),
    sa.Column('creado_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.ForeignKeyConstraint(['propietario_id'], ['jugador.id'], name=op.f('fk_regalo_propietario_id_jugador'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['regalingo_id'], ['regalingo.id'], name=op.f('fk_regalo_regalingo_id_regalingo'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_regalo')),
    sa.UniqueConstraint('regalingo_id', 'numero', name=op.f('uq_regalo_regalingo_id_numero')),
    sa.UniqueConstraint('regalingo_id', 'propietario_id', name=op.f('uq_regalo_regalingo_id_propietario_id'))
    )
    with op.batch_alter_table('regalo', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_regalo_regalingo_id'), ['regalingo_id'], unique=False)

    op.create_table('reparto',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('regalingo_id', sa.Integer(), nullable=False),
    sa.Column('jugador_id', sa.Integer(), nullable=False),
    sa.Column('premios_podio', sa.Integer(), nullable=False),
    sa.Column('premios_trofeos', sa.Integer(), nullable=False),
    sa.Column('orden', sa.Integer(), nullable=False),
    sa.Column('sacados', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['jugador_id'], ['jugador.id'], name=op.f('fk_reparto_jugador_id_jugador'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['regalingo_id'], ['regalingo.id'], name=op.f('fk_reparto_regalingo_id_regalingo'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_reparto')),
    sa.UniqueConstraint('regalingo_id', 'jugador_id', name=op.f('uq_reparto_regalingo_id_jugador_id'))
    )
    with op.batch_alter_table('reparto', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_reparto_regalingo_id'), ['regalingo_id'], unique=False)

    op.create_table('trofeo',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('regalingo_id', sa.Integer(), nullable=False),
    sa.Column('clave', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('jugador_id', sa.Integer(), nullable=False),
    sa.Column('detalle', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('orden', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['jugador_id'], ['jugador.id'], name=op.f('fk_trofeo_jugador_id_jugador'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['regalingo_id'], ['regalingo.id'], name=op.f('fk_trofeo_regalingo_id_regalingo'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_trofeo'))
    )
    with op.batch_alter_table('trofeo', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_trofeo_regalingo_id'), ['regalingo_id'], unique=False)

    op.create_table('voto',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('regalingo_id', sa.Integer(), nullable=False),
    sa.Column('votante_id', sa.Integer(), nullable=False),
    sa.Column('regalo_id', sa.Integer(), nullable=False),
    sa.Column('votado_id', sa.Integer(), nullable=True),
    sa.Column('es_mio', sa.Boolean(), nullable=False),
    sa.Column('introducido_por_admin', sa.Boolean(), nullable=False),
    sa.Column('actualizado_en', sqlmodel.sql.sqltypes.UTCDateTime(), nullable=False),
    sa.CheckConstraint('(es_mio = 1 AND votado_id IS NULL) OR (es_mio = 0 AND votado_id IS NOT NULL)', name='ck_voto_es_mio_o_nombre'),
    sa.CheckConstraint('votado_id IS NULL OR votado_id != votante_id', name='ck_voto_no_a_si_mismo'),
    sa.ForeignKeyConstraint(['regalingo_id'], ['regalingo.id'], name=op.f('fk_voto_regalingo_id_regalingo'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['regalo_id'], ['regalo.id'], name=op.f('fk_voto_regalo_id_regalo'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['votado_id'], ['jugador.id'], name=op.f('fk_voto_votado_id_jugador'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['votante_id'], ['jugador.id'], name=op.f('fk_voto_votante_id_jugador'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_voto')),
    sa.UniqueConstraint('votante_id', 'regalo_id', name=op.f('uq_voto_votante_id_regalo_id')),
    sa.UniqueConstraint('votante_id', 'votado_id', name=op.f('uq_voto_votante_id_votado_id'))
    )
    with op.batch_alter_table('voto', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_voto_regalingo_id'), ['regalingo_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_voto_regalo_id'), ['regalo_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_voto_votante_id'), ['votante_id'], unique=False)
        batch_op.create_index('ux_voto_es_mio', ['votante_id'], unique=True, sqlite_where=sa.text('es_mio = 1'))



def downgrade() -> None:
    with op.batch_alter_table('voto', schema=None) as batch_op:
        batch_op.drop_index('ux_voto_es_mio', sqlite_where=sa.text('es_mio = 1'))
        batch_op.drop_index(batch_op.f('ix_voto_votante_id'))
        batch_op.drop_index(batch_op.f('ix_voto_regalo_id'))
        batch_op.drop_index(batch_op.f('ix_voto_regalingo_id'))

    op.drop_table('voto')
    with op.batch_alter_table('trofeo', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_trofeo_regalingo_id'))

    op.drop_table('trofeo')
    with op.batch_alter_table('reparto', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_reparto_regalingo_id'))

    op.drop_table('reparto')
    with op.batch_alter_table('regalo', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_regalo_regalingo_id'))

    op.drop_table('regalo')
    with op.batch_alter_table('regalingo', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_regalingo_codigo'))
        batch_op.drop_index(batch_op.f('ix_regalingo_admin_token'))

    op.drop_table('regalingo')
    with op.batch_alter_table('jugador', schema=None) as batch_op:
        batch_op.drop_index('ux_jugador_nombre')
        batch_op.drop_index(batch_op.f('ix_jugador_token'))
        batch_op.drop_index(batch_op.f('ix_jugador_regalingo_id'))

    op.drop_table('jugador')
