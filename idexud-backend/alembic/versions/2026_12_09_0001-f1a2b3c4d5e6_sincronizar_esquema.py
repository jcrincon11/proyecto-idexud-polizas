"""sincronizar esquema: igualar BD creada por migraciones con los modelos

Las bases creadas en su momento con create_all() y las creadas con
"alembic upgrade head" quedaban con pequeñas diferencias. Esta migración
las iguala. Todas las sentencias son idempotentes: en una base que ya
coincide con los modelos no cambian nada.

Revision ID: f1a2b3c4d5e6
Revises: 206fe0d3ce5c
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, None] = "206fe0d3ce5c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Defaults: los modelos los manejan en Python, no en el servidor.
    op.execute("ALTER TABLE corredores ALTER COLUMN activo DROP DEFAULT")
    for col in ("prorrogado", "num_prorrogas", "num_modificaciones", "activo"):
        op.execute(f"ALTER TABLE proyectos_siexud ALTER COLUMN {col} DROP DEFAULT")

    # Unicidad de corredores.empresa: un índice único (como define el modelo)
    # en lugar de constraint + índice no único.
    op.execute("ALTER TABLE corredores DROP CONSTRAINT IF EXISTS uq_corredores_empresa")
    op.execute("DROP INDEX IF EXISTS ix_corredores_empresa")
    op.execute("CREATE UNIQUE INDEX ix_corredores_empresa ON corredores (empresa)")

    op.execute(
        "COMMENT ON COLUMN polizas.orden_pago_numero IS 'Número de la Orden de Pago'"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_polizas_estado_cartera ON polizas (estado_cartera)"
    )


def downgrade() -> None:
    # Los cambios son de normalización; no se revierten.
    pass
