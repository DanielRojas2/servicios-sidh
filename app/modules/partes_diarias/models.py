"""Modelos SQLAlchemy Maestro-Detalle: ParteDiaria y ParteDiariaDetalle."""

from datetime import UTC, date, datetime, time
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import EstadoCivilEnum, EstadoParteDiariaEnum, TipoMovimientoEnum


class ParteDiaria(Base):
    """Cabecera de carga diaria por establecimiento (1 registro por establecimiento y fecha).

    Soporta días sin movimiento (sin_movimiento=True / 'S/M') y archivo de respaldo
    con control criptográfico de unicidad (SHA-256) e integridad (HMAC-SHA256 + metadatos).
    """

    __tablename__ = "partes_diarias"
    __table_args__ = (
        UniqueConstraint(
            "id_establecimiento",
            "fecha",
            name="uq_partediaria_establecimiento_fecha",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_establecimiento: Mapped[int] = mapped_column(
        Integer, ForeignKey("establecimientos.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    fecha: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    estado: Mapped[EstadoParteDiariaEnum] = mapped_column(
        Enum(EstadoParteDiariaEnum, name="estado_partediaria_enum", native_enum=False),
        default=EstadoParteDiariaEnum.ENVIADA,
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    sin_movimiento: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)
    enviada_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Respaldo documental (JPG, PNG, WEBP, PDF) con control de unicidad e integridad
    respaldo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    respaldo_nombre_original: Mapped[str | None] = mapped_column(String(255), nullable=True)
    respaldo_mime_type: Mapped[str | None] = mapped_column(String(50), nullable=True)
    respaldo_tamano_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    respaldo_sha256: Mapped[str | None] = mapped_column(
        String(64), unique=True, nullable=True, index=True
    )
    respaldo_hmac: Mapped[str | None] = mapped_column(String(64), nullable=True)
    respaldo_metadatos: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    registrado_por: Mapped[int] = mapped_column(
        Integer, ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
    actualizado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
        nullable=False,
    )

    detalles: Mapped[list["ParteDiariaDetalle"]] = relationship(
        "ParteDiariaDetalle",
        back_populates="parte_diaria",
        cascade="all, delete-orphan",
        lazy="selectin",
    )


class ParteDiariaDetalle(Base):
    """Detalle de cada huésped/movimiento dentro de una Parte Diaria (LLEGO, SALIO, PERMANECE)."""

    __tablename__ = "partes_diarias_detalle"
    __table_args__ = (
        CheckConstraint(
            "edad IS NULL OR (edad >= 1 AND edad <= 100)",
            name="ck_partediaria_detalle_edad_rango",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_partediaria: Mapped[int] = mapped_column(
        Integer, ForeignKey("partes_diarias.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo_movimiento: Mapped[TipoMovimientoEnum] = mapped_column(
        Enum(TipoMovimientoEnum, name="tipo_movimiento_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    hora_movimiento: Mapped[time | None] = mapped_column(Time, nullable=True)
    nombre_completo: Mapped[str] = mapped_column(String(150), nullable=False)
    procedencia: Mapped[str | None] = mapped_column(String(100), nullable=True)
    nro_ci_pasaporte: Mapped[str | None] = mapped_column(String(20), nullable=True, index=True)
    edad: Mapped[int | None] = mapped_column(Integer, nullable=True)
    estado_civil: Mapped[EstadoCivilEnum | None] = mapped_column(
        Enum(EstadoCivilEnum, name="estado_civil_enum", native_enum=False),
        nullable=True,
    )
    id_habitacionestablecimiento: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("habitaciones_establecimiento.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    id_nacionalidad: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("nacionalidades.id", ondelete="RESTRICT"), nullable=True
    )
    id_profesion: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("profesiones.id", ondelete="RESTRICT"), nullable=True
    )
    registrado_por: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    parte_diaria: Mapped[ParteDiaria] = relationship("ParteDiaria", back_populates="detalles")
