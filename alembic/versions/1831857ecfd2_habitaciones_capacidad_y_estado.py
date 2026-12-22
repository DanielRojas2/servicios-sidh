"""habitaciones_capacidad_y_estado

Revision ID: 1831857ecfd2
Revises: 1857842d5292
Create Date: 2026-12-21 10:30:09.284422
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "1831857ecfd2"
down_revision: str | None = "1857842d5292"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "habitaciones_establecimiento",
        sa.Column("capacidad_maxima", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "habitaciones_establecimiento",
        sa.Column("ocupantes_actuales", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "habitaciones_establecimiento",
        sa.Column(
            "estado",
            sa.Enum("LIBRE", "OCUPADA", name="estado_habitacion_enum", native_enum=False),
            nullable=False,
            server_default="LIBRE",
        ),
    )
    op.create_index(
        op.f("ix_habitaciones_establecimiento_estado"),
        "habitaciones_establecimiento",
        ["estado"],
        unique=False,
    )
    op.create_check_constraint(
        "ck_habitacion_capacidad_rango",
        "habitaciones_establecimiento",
        "capacidad_maxima >= 1 AND capacidad_maxima <= 50",
    )
    op.create_check_constraint(
        "ck_habitacion_ocupantes_rango",
        "habitaciones_establecimiento",
        "ocupantes_actuales >= 0 AND ocupantes_actuales <= capacidad_maxima",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_habitacion_ocupantes_rango", "habitaciones_establecimiento", type_="check"
    )
    op.drop_constraint(
        "ck_habitacion_capacidad_rango", "habitaciones_establecimiento", type_="check"
    )
    op.drop_index(
        op.f("ix_habitaciones_establecimiento_estado"),
        table_name="habitaciones_establecimiento",
    )
    op.drop_column("habitaciones_establecimiento", "estado")
    op.drop_column("habitaciones_establecimiento", "ocupantes_actuales")
    op.drop_column("habitaciones_establecimiento", "capacidad_maxima")
