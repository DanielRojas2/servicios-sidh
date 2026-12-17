"""Modelo SQLAlchemy de Dependiente."""

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Dependiente(Base):
    """Personal dependiente habilitado por un Gerente/Propietario para cargar Partes Diarias."""

    __tablename__ = "dependientes"
    __table_args__ = (
        UniqueConstraint(
            "nombres",
            "ap_paterno",
            "ap_materno",
            "ci",
            name="uq_dependiente_persona_ci",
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
    id_establecimiento: Mapped[int] = mapped_column(
        Integer, ForeignKey("establecimientos.id", ondelete="CASCADE"), nullable=False, index=True
    )
