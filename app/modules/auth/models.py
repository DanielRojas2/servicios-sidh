"""Modelos SQLAlchemy para usuarios del sistema y revocación de tokens JWT."""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Enum, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.enums import EstadoUsuarioEnum, RolEnum


class Usuario(Base):
    """Credenciales y rol RBAC de los usuarios (Admin, Gerente/Propietario, Dependiente)."""

    __tablename__ = "usuarios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    correo: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    rol: Mapped[RolEnum] = mapped_column(
        Enum(RolEnum, name="rol_enum", native_enum=False),
        nullable=False,
        index=True,
    )
    estado: Mapped[EstadoUsuarioEnum] = mapped_column(
        Enum(EstadoUsuarioEnum, name="estado_usuario_enum", native_enum=False),
        default=EstadoUsuarioEnum.PENDIENTE,
        nullable=False,
        index=True,
    )
    intentos_fallidos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    bloqueado_hasta: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ultimo_acceso: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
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


class TokenRevocado(Base):
    """Lista de revocación de JWT (JTI) para logout seguro y rotación de refresh tokens."""

    __tablename__ = "tokens_revocados"

    jti: Mapped[str] = mapped_column(String(64), primary_key=True)
    expira_en: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revocado_en: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )
