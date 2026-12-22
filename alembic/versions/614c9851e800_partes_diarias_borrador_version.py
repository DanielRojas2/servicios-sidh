"""partes_diarias_borrador_version

Revision ID: 614c9851e800
Revises: 1831857ecfd2
Create Date: 2026-12-21 10:51:45.084775
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "614c9851e800"
down_revision: str | None = "1831857ecfd2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "partes_diarias",
        sa.Column(
            "estado",
            sa.Enum("BORRADOR", "ENVIADA", name="estado_partediaria_enum", native_enum=False),
            nullable=False,
            server_default="ENVIADA",
        ),
    )
    op.add_column(
        "partes_diarias",
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "partes_diarias",
        sa.Column("enviada_en", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        op.f("ix_partes_diarias_estado"),
        "partes_diarias",
        ["estado"],
        unique=False,
    )
    op.add_column(
        "partes_diarias_detalle",
        sa.Column("registrado_por", sa.Integer(), nullable=True),
    )
    op.add_column(
        "partes_diarias_detalle",
        sa.Column(
            "creado_en",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
    )
    op.create_foreign_key(
        "fk_partediaria_detalle_registrado_por",
        "partes_diarias_detalle",
        "usuarios",
        ["registrado_por"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_partediaria_detalle_registrado_por",
        "partes_diarias_detalle",
        type_="foreignkey",
    )
    op.drop_column("partes_diarias_detalle", "creado_en")
    op.drop_column("partes_diarias_detalle", "registrado_por")
    op.drop_index(op.f("ix_partes_diarias_estado"), table_name="partes_diarias")
    op.drop_column("partes_diarias", "enviada_en")
    op.drop_column("partes_diarias", "version")
    op.drop_column("partes_diarias", "estado")
