"""Modelo SQLAlchemy para Estadística Hotelera mensual con respaldo criptográfico."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class EstadisticaHotelera(Base):
    """Formulario mensual de Estadísticas Hoteleras (1 entrega por establecimiento, año y mes).

    Se construye automáticamente a partir de las Partes Diarias del mes y la configuración
    de habitaciones del establecimiento. Plazo límite: día 5 del mes siguiente a las 23:59:59.
    """

    __tablename__ = "estadisticas_hoteleras"
    __table_args__ = (
        UniqueConstraint(
            "id_establecimiento",
            "anio",
            "mes",
            name="uq_estadistica_establecimiento_periodo",
        ),
        CheckConstraint("mes >= 1 AND mes <= 12", name="ck_estadistica_mes_rango"),
        CheckConstraint("anio >= 2020 AND anio <= 2100", name="ck_estadistica_anio_rango"),
        CheckConstraint(
            "empleados_permanentes >= 0 AND empleados_eventuales >= 0",
            name="ck_estadistica_empleados_no_negativos",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    id_establecimiento: Mapped[int] = mapped_column(
        Integer, ForeignKey("establecimientos.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    anio: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    mes: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    ciudad: Mapped[str] = mapped_column(String(80), default="Oruro", nullable=False)

    # Sección B: Empleados
    empleados_permanentes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    empleados_eventuales: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_empleados: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Sección C: Resumen de capacidad
    total_habitaciones: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_plazas_camas: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Resumen cuantitativo del mes (Nacionales vs Extranjeros)
    total_ingresos_nacionales: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_permanencias_nacionales: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_ingresos_extranjeros: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_permanencias_extranjeros: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Snapshot completo inmutable (Secciones A, B, C, Matriz Días x Nacionalidades, Resumen)
    datos_calculados: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    observaciones: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Respaldo físico con validación SHA-256 (único) + HMAC-SHA256 (anti-alteración)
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
