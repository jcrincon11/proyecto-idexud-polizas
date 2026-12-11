"""Mover a valor_prima el valor de las pólizas importadas (E-25)

Las pólizas importadas traían la prima pagada en valor_asegurado y dejaban
valor_prima vacío. Como la cartera (reintegro) se calcula sobre la prima,
los totales de cartera daban $0. El equipo confirmó (2026-12-10) que ese
valor es la prima.

- Solo toca pólizas sin prima y con valor mayor a $1 ($1 es el marcador de
  "sin valor" de la importación).
- valor_asegurado no se cambia: es obligatorio y el valor real no se conoce;
  debe cargarse a mano o con la lectura de PDF (N-07).

Revision ID: d4e5f6a7b8c9
Revises: c3d4e5f6a7b8
Create Date: 2026-12-10 15:00:00
"""

from typing import Sequence, Union

from alembic import op

revision: str = "d4e5f6a7b8c9"
down_revision: Union[str, None] = "c3d4e5f6a7b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "UPDATE polizas SET valor_prima = valor_asegurado "
        "WHERE valor_prima IS NULL AND valor_asegurado > 1"
    )


def downgrade() -> None:
    # Deshace solo las filas que quedaron igual a como las dejó upgrade().
    op.execute("UPDATE polizas SET valor_prima = NULL WHERE valor_prima = valor_asegurado")
