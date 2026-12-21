"""Modelos SQLAlchemy de GerentePropietario y Establecimiento."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.enums import EstadoEstablecimientoEnum


class GerentePropietario(Base):
    """Gerente o propietario responsable de uno o más establecimientos (1:N)."""

    __tablename__ = "gerentes_propietarios"
    __table_args__ = (
        UniqueConstraint(
            "nombres",
            "ap_paterno",
            "ap_materno",
            "ci",
            name="uq_gerente_persona_ci",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_usuario: Mapped[int] = mapped_column(
        Integer, ForeignKey("usuarios.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
    nombres: Mapped[str] = mapped_column(String(50), nullable=False)
    ap_paterno: Mapped[str] = mapped_column(String(50), nullable=False)
    ap_materno: Mapped[str] = mapped_column(String(50), nullable=False)
    ci: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    celular: Mapped[str] = mapped_column(String(8), nullable=False)
    correo: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)


class Establecimiento(Base):
    """Establecimiento de hospedaje (Hotel, Apart Hotel, Hostal, Residencial, Alojamiento)."""

    __tablename__ = "establecimientos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nombre: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    direccion: Mapped[str] = mapped_column(String(150), nullable=False)
    coordenadas: Mapped[str] = mapped_column(String(150), nullable=False)
    contacto: Mapped[str | None] = mapped_column(String(8), nullable=True)
    id_categoria: Mapped[int] = mapped_column(
        Integer, ForeignKey("categorias.id", ondelete="RESTRICT"), nullable=False
    )
    id_tipoestablecimiento: Mapped[int] = mapped_column(
        Integer, ForeignKey("tipos_establecimiento.id", ondelete="RESTRICT"), nullable=False
    )
    id_gerentepropietario: Mapped[int] = mapped_column(
        Integer, ForeignKey("gerentes_propietarios.id", ondelete="RESTRICT"), nullable=False
    )
    estado: Mapped[EstadoEstablecimientoEnum] = mapped_column(
        Enum(EstadoEstablecimientoEnum, name="estado_establecimiento_enum", native_enum=False),
        default=EstadoEstablecimientoEnum.PENDIENTE,
        nullable=False,
        index=True,
    )
    observacion_revision: Mapped[str | None] = mapped_column(Text, nullable=True)
    aprobado_por: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("usuarios.id", ondelete="SET NULL"), nullable=True
    )
    aprobado_en: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    gerente: Mapped[GerentePropietario] = relationship("GerentePropietario", lazy="joined")
