"""Extensiones de PostgreSQL que usa la aplicación

Antes solo las creaba docker/postgres/init/01_extensions.sql, así que una base
creada fuera de Docker (o la de pruebas) fallaba en la búsqueda global, que
usa unaccent(). Ahora las migraciones las garantizan.

Revision ID: c3d4e5f6a7b8
Revises: b2c3d4e5f6a7
Create Date: 2026-12-10 01:00:00
"""

from typing import Sequence, Union

from alembic import op

revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, None] = "b2c3d4e5f6a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS "unaccent"')
    op.execute('CREATE EXTENSION IF NOT EXISTS "pg_trgm"')


def downgrade() -> None:
    # Se dejan instaladas: otras bases u objetos pueden depender de ellas.
    pass
