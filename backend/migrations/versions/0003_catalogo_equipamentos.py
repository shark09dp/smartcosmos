"""Catálogo de equipamentos para todos os tipos (substitui camera_catalog), oculares e acessórios.

O catálogo é só carga do seed (`python -m src.cli seed`, que roda ao subir o backend): a tabela antiga é descartada
sem migrar dados. O equipamento do usuário não aponta para o catálogo (guarda só `catalog_model` no specs).

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-18 10:30:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('equipment_catalog',
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('brand', sa.String(length=60), nullable=False),
    sa.Column('model', sa.String(length=120), nullable=False),
    sa.Column('category', sa.String(length=30), nullable=True),
    sa.Column('year', sa.Integer(), nullable=True),
    sa.Column('specs', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('notes', sa.String(length=300), nullable=True),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('kind', 'brand', 'model', name='uq_equipment_catalog_item')
    )
    op.create_index(op.f('ix_equipment_catalog_kind'), 'equipment_catalog', ['kind'], unique=False)
    op.drop_table('camera_catalog')


def downgrade() -> None:
    op.create_table('camera_catalog',
    sa.Column('brand', sa.String(length=40), nullable=False),
    sa.Column('model', sa.String(length=80), nullable=False),
    sa.Column('category', sa.String(length=20), nullable=False),
    sa.Column('sensor_width_mm', sa.Numeric(precision=6, scale=2), nullable=False),
    sa.Column('sensor_height_mm', sa.Numeric(precision=6, scale=2), nullable=False),
    sa.Column('resolution_x', sa.Integer(), nullable=False),
    sa.Column('resolution_y', sa.Integer(), nullable=False),
    sa.Column('pixel_size_um', sa.Numeric(precision=5, scale=2), nullable=False),
    sa.Column('cfa_pattern', sa.String(length=10), nullable=True),
    sa.Column('extra', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('id', sa.UUID(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('model')
    )
    op.drop_index(op.f('ix_equipment_catalog_kind'), table_name='equipment_catalog')
    op.drop_table('equipment_catalog')
