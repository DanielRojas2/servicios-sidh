"""Modelo SQLAlchemy para auditoría inmutable de eventos de seguridad y negocio."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AuditoriaEvento(Base):
    """Registro inmutable de acciones relevantes (ISO 27001 / PISI)."""

    __tablename__ = "auditoria_eventos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    usuario_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("usuarios.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    accion: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entidad: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entidad_id: Mapped[str | None] = mapped_column(String(50), nullable=True)
    ip_origen: Mapped[str | None] = mapped_column(String(45), nullable=True)
    detalle_sanitizado: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    creado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
        index=True,
    )
