"""Modelos SQLAlchemy de Habitacion y HabitacionEstablecimiento."""

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Habitacion(Base):
    __tablename__ = "habitaciones"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    id_tipohabitacion: Mapped[int] = mapped_column(
        Integer, ForeignKey("tipos_habitaciones.id", ondelete="RESTRICT"), nullable=False
    )


class HabitacionEstablecimiento(Base):
    """Asociación N:N entre Establecimiento y Habitación con PK surrogate para ParteDiaria."""

    __tablename__ = "habitaciones_establecimiento"
    __table_args__ = (
        UniqueConstraint(
            "id_establecimiento",
            "id_habitacion",
            name="uq_habitacion_establecimiento",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_establecimiento: Mapped[int] = mapped_column(
        Integer, ForeignKey("establecimientos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    id_habitacion: Mapped[int] = mapped_column(
        Integer, ForeignKey("habitaciones.id", ondelete="RESTRICT"), nullable=False
    )
    nro_pieza: Mapped[str | None] = mapped_column(String(20), nullable=True)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)
