"""tarjetas con mensajes

Revision ID: d0e1f2a3b4c5
Revises: c9d0e1f2a3b4
Create Date: 2026-12-05

Crea `tarjetas`: las tarjetas escritas a mano que llegaron con los
regalos, fotografiadas.

Tabla propia y no una columna mas en `fotos_regalo` porque no toda
tarjeta viene con un regalo: hay quien trae solo la tarjeta, y colgarla
de `regalos` obligaria a inventar un regalo vacio para poder guardarla.

`persona` va indexada y como texto libre, igual que en los regalos: es
lo que permite preguntar despues que regalo y que escribio la misma
persona. Vacia es un estado valido — una tarjeta sin firmar.
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "d0e1f2a3b4c5"
down_revision: Union[str, None] = "c9d0e1f2a3b4"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "tarjetas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("persona", sa.String(length=255), nullable=False, server_default=""),
        sa.Column("mensaje", sa.Text(), nullable=True),
        sa.Column("imagen_url", sa.String(length=2000), nullable=True),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tarjetas_persona", "tarjetas", ["persona"])


def downgrade() -> None:
    op.drop_index("ix_tarjetas_persona", table_name="tarjetas")
    op.drop_table("tarjetas")
