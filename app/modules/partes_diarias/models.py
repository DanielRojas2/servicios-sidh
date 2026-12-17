"""Modelo SQLAlchemy de ParteDiaria."""

from datetime import UTC, date, datetime, time

from sqlalchemy import CheckConstraint, Date, DateTime, Enum, ForeignKey, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import EstadoCivilEnum


class ParteDiaria(Base):
    """Registro diario de ingreso, permanencia y salida de huéspedes."""

    __tablename__ = "partes_diarias"
    __table_args__ = (
        CheckConstraint("edad >= 1 AND edad <= 100", name="ck_partediaria_edad_rango"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre_completo: Mapped[str] = mapped_column(String(150), nullable=False)
    procedencia: Mapped[str | None] = mapped_column(String(100), nullable=True)
    nro_ci_pasaporte: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    edad: Mapped[int] = mapped_column(Integer, nullable=False)
    estado_civil: Mapped[EstadoCivilEnum] = mapped_column(
        Enum(EstadoCivilEnum, name="estado_civil_enum", native_enum=False),
        nullable=False,
    )
    id_habitacionestablecimiento: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("habitaciones_establecimiento.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    id_nacionalidad: Mapped[int] = mapped_column(
        Integer, ForeignKey("nacionalidades.id", ondelete="RESTRICT"), nullable=False
    )
    id_profesion: Mapped[int] = mapped_column(
        Integer, ForeignKey("profesiones.id", ondelete="RESTRICT"), nullable=False
    )
    fecha_ingreso: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    hora_ingreso: Mapped[time] = mapped_column(Time, nullable=False)
    fecha_salida: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    hora_salida: Mapped[time | None] = mapped_column(Time, nullable=True)
    registrado_por: Mapped[int] = mapped_column(
        Integer, ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
