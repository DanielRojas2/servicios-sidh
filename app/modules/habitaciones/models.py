"""Modelo SQLAlchemy de HabitacionEstablecimiento conectado directamente a TipoHabitacion."""

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.catalogos.models import TipoHabitacion


class HabitacionEstablecimiento(Base):
    """Pieza o habitación registrada en un establecimiento, clasificada por TipoHabitacion."""

    __tablename__ = "habitaciones_establecimiento"
    __table_args__ = (
        UniqueConstraint(
            "id_establecimiento",
            "nro_pieza",
            name="uq_establecimiento_nro_pieza",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_establecimiento: Mapped[int] = mapped_column(
        Integer, ForeignKey("establecimientos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    id_tipohabitacion: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("tipos_habitaciones.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    nro_pieza: Mapped[str] = mapped_column(String(20), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)

    tipo_habitacion: Mapped[TipoHabitacion] = relationship("TipoHabitacion", lazy="joined")
