"""Repositorio y servicio de auditoría (Protocol + SQLAlchemy)."""

from datetime import UTC, datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auditoria.models import AuditoriaEvento


class AuditoriaRepositoryProtocol(Protocol):
    def registrar(
        self,
        *,
        usuario_id: int | None,
        accion: str,
        entidad: str,
        entidad_id: str | None = None,
        ip_origen: str | None = None,
        detalle_sanitizado: dict[str, Any] | None = None,
    ) -> Any: ...

    def listar(self, *, limit: int = 100, offset: int = 0) -> list[Any]: ...


class SqlAlchemyAuditoriaRepository:
    def __init__(self, db: Session):
        self._db = db

    def registrar(
        self,
        *,
        usuario_id: int | None,
        accion: str,
        entidad: str,
        entidad_id: str | None = None,
        ip_origen: str | None = None,
        detalle_sanitizado: dict[str, Any] | None = None,
    ) -> AuditoriaEvento:
        evento = AuditoriaEvento(
            usuario_id=usuario_id,
            accion=accion,
            entidad=entidad,
            entidad_id=entidad_id,
            ip_origen=ip_origen,
            detalle_sanitizado=detalle_sanitizado,
            creado_en=datetime.now(UTC),
        )
        self._db.add(evento)
        self._db.commit()
        self._db.refresh(evento)
        return evento

    def listar(self, *, limit: int = 100, offset: int = 0) -> list[AuditoriaEvento]:
        stmt = (
            select(AuditoriaEvento)
            .order_by(AuditoriaEvento.creado_en.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self._db.scalars(stmt).all())
