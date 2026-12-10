"""tipo de alerta DOCUMENTO (corredor cargó un documento desde el portal)

Revision ID: b2c3d4e5f6a7
Revises: a7b8c9d0e1f2
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: Union[str, None] = "a7b8c9d0e1f2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # PostgreSQL >= 12 permite ADD VALUE dentro de una transacción
    # (el valor nuevo no se usa en esta misma migración).
    op.execute("ALTER TYPE tipo_alerta_enum ADD VALUE IF NOT EXISTS 'DOCUMENTO'")


def downgrade() -> None:
    # PostgreSQL no permite quitar valores de un enum; se deja.
    pass
