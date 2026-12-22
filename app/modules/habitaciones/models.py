"""Modelo SQLAlchemy de HabitacionEstablecimiento con capacidad máxima y estado."""

from sqlalchemy import CheckConstraint, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import EstadoHabitacionEnum
from app.modules.catalogos.models import TipoHabitacion


class HabitacionEstablecimiento(Base):
    """Pieza o habitación registrada en un establecimiento, con capacidad y estado operativo."""

    __tablename__ = "habitaciones_establecimiento"
    __table_args__ = (
        UniqueConstraint(
            "id_establecimiento",
            "nro_pieza",
            name="uq_establecimiento_nro_pieza",
        ),
        CheckConstraint(
            "capacidad_maxima >= 1 AND capacidad_maxima <= 50",
            name="ck_habitacion_capacidad_rango",
        ),
        CheckConstraint(
            "ocupantes_actuales >= 0 AND ocupantes_actuales <= capacidad_maxima",
            name="ck_habitacion_ocupantes_rango",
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
    capacidad_maxima: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    ocupantes_actuales: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    estado: Mapped[EstadoHabitacionEnum] = mapped_column(
        Enum(EstadoHabitacionEnum, name="estado_habitacion_enum", native_enum=False),
        default=EstadoHabitacionEnum.LIBRE,
        nullable=False,
        index=True,
    )
    descripcion: Mapped[str | None] = mapped_column(Text, nullable=True)

    tipo_habitacion: Mapped[TipoHabitacion] = relationship("TipoHabitacion", lazy="joined")
