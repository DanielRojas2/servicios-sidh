"""simplificar_habitaciones_establecimiento

Revision ID: 1857842d5292
Revises: fb6f1eb51e29
Create Date: 2026-12-21 00:13:22.015758
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "1857842d5292"
down_revision: str | None = "fb6f1eb51e29"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Agregar id_tipohabitacion inicialmente nullable para migrar datos existentes si los hubiera
    op.add_column(
        "habitaciones_establecimiento",
        sa.Column("id_tipohabitacion", sa.Integer(), nullable=True),
    )
    op.execute(
        """
        UPDATE habitaciones_establecimiento he
        SET id_tipohabitacion = h.id_tipohabitacion
        FROM habitaciones h
        WHERE he.id_habitacion = h.id
        """
    )
    op.execute(
        """
        UPDATE habitaciones_establecimiento
        SET nro_pieza = 'P-' || id::text
        WHERE nro_pieza IS NULL OR TRIM(nro_pieza) = ''
        """
    )

    # 2. Aplicar NOT NULL, FK nombrada, índice y unicidad por (id_establecimiento, nro_pieza)
    op.alter_column("habitaciones_establecimiento", "id_tipohabitacion", nullable=False)
    op.alter_column(
        "habitaciones_establecimiento",
        "nro_pieza",
        existing_type=sa.VARCHAR(length=20),
        nullable=False,
    )
    op.drop_constraint(
        "uq_habitacion_establecimiento",
        "habitaciones_establecimiento",
        type_="unique",
    )
    op.drop_constraint(
        "habitaciones_establecimiento_id_habitacion_fkey",
        "habitaciones_establecimiento",
        type_="foreignkey",
    )
    op.create_index(
        op.f("ix_habitaciones_establecimiento_id_tipohabitacion"),
        "habitaciones_establecimiento",
        ["id_tipohabitacion"],
        unique=False,
    )
    op.create_unique_constraint(
        "uq_establecimiento_nro_pieza",
        "habitaciones_establecimiento",
        ["id_establecimiento", "nro_pieza"],
    )
    op.create_foreign_key(
        "fk_habitaciones_establecimiento_id_tipohabitacion",
        "habitaciones_establecimiento",
        "tipos_habitaciones",
        ["id_tipohabitacion"],
        ["id"],
        ondelete="RESTRICT",
    )

    # 3. Eliminar columna obsoleta y tabla intermedia habitaciones
    op.drop_column("habitaciones_establecimiento", "id_habitacion")
    op.drop_table("habitaciones")


def downgrade() -> None:
    op.create_table(
        "habitaciones",
        sa.Column("id", sa.INTEGER(), autoincrement=True, nullable=False),
        sa.Column("descripcion", sa.TEXT(), autoincrement=False, nullable=False),
        sa.Column("id_tipohabitacion", sa.INTEGER(), autoincrement=False, nullable=False),
        sa.ForeignKeyConstraint(
            ["id_tipohabitacion"],
            ["tipos_habitaciones.id"],
            name="habitaciones_id_tipohabitacion_fkey",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name="habitaciones_pkey"),
    )
    op.add_column(
        "habitaciones_establecimiento",
        sa.Column("id_habitacion", sa.INTEGER(), autoincrement=False, nullable=True),
    )
    op.drop_constraint(
        "fk_habitaciones_establecimiento_id_tipohabitacion",
        "habitaciones_establecimiento",
        type_="foreignkey",
    )
    op.drop_constraint(
        "uq_establecimiento_nro_pieza",
        "habitaciones_establecimiento",
        type_="unique",
    )
    op.drop_index(
        op.f("ix_habitaciones_establecimiento_id_tipohabitacion"),
        table_name="habitaciones_establecimiento",
    )
    op.create_foreign_key(
        "habitaciones_establecimiento_id_habitacion_fkey",
        "habitaciones_establecimiento",
        "habitaciones",
        ["id_habitacion"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_unique_constraint(
        "uq_habitacion_establecimiento",
        "habitaciones_establecimiento",
        ["id_establecimiento", "id_habitacion"],
    )
    op.alter_column(
        "habitaciones_establecimiento",
        "nro_pieza",
        existing_type=sa.VARCHAR(length=20),
        nullable=True,
    )
    op.drop_column("habitaciones_establecimiento", "id_tipohabitacion")
