"""Repositorio Maestro-Detalle de Partes Diarias (Protocol + SQLAlchemy)."""

from datetime import UTC, date, datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.modules.partes_diarias.models import ParteDiaria, ParteDiariaDetalle


class PartesDiariasRepositoryProtocol(Protocol):
    def get_by_id(self, parte_id: int) -> Any | None: ...
    def get_by_establecimiento_y_fecha(
        self, *, id_establecimiento: int, fecha: date
    ) -> Any | None: ...
    def exists_respaldo_sha256(self, sha256: str) -> bool: ...
    def create_parte_con_detalles(
        self,
        *,
        id_establecimiento: int,
        fecha: date,
        sin_movimiento: bool,
        observaciones: str | None,
        registrado_por: int,
        detalles_data: list[dict[str, Any]],
    ) -> Any: ...
    def save_parte(self, parte: Any) -> Any: ...
    def list_partes(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        fecha: date | None = None,
        sin_movimiento: bool | None = None,
    ) -> list[Any]: ...


class SqlAlchemyPartesDiariasRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_by_id(self, parte_id: int) -> ParteDiaria | None:
        stmt = (
            select(ParteDiaria)
            .options(selectinload(ParteDiaria.detalles))
            .where(ParteDiaria.id == parte_id)
        )
        return self._db.scalar(stmt)

    def get_by_establecimiento_y_fecha(
        self, *, id_establecimiento: int, fecha: date
    ) -> ParteDiaria | None:
        stmt = (
            select(ParteDiaria)
            .options(selectinload(ParteDiaria.detalles))
            .where(
                ParteDiaria.id_establecimiento == id_establecimiento,
                ParteDiaria.fecha == fecha,
            )
        )
        return self._db.scalar(stmt)

    def exists_respaldo_sha256(self, sha256: str) -> bool:
        stmt = select(ParteDiaria.id).where(ParteDiaria.respaldo_sha256 == sha256)
        return self._db.scalar(stmt) is not None

    def create_parte_con_detalles(
        self,
        *,
        id_establecimiento: int,
        fecha: date,
        sin_movimiento: bool,
        observaciones: str | None,
        registrado_por: int,
        detalles_data: list[dict[str, Any]],
    ) -> ParteDiaria:
        parte = ParteDiaria(
            id_establecimiento=id_establecimiento,
            fecha=fecha,
            sin_movimiento=sin_movimiento,
            observaciones=observaciones,
            registrado_por=registrado_por,
        )
        for item in detalles_data:
            parte.detalles.append(ParteDiariaDetalle(**item))
        self._db.add(parte)
        self._db.commit()
        self._db.refresh(parte)
        return parte

    def save_parte(self, parte: ParteDiaria) -> ParteDiaria:
        parte.actualizado_en = datetime.now(UTC)
        self._db.add(parte)
        self._db.commit()
        self._db.refresh(parte)
        return parte

    def list_partes(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        fecha: date | None = None,
        sin_movimiento: bool | None = None,
    ) -> list[ParteDiaria]:
        stmt = (
            select(ParteDiaria)
            .options(selectinload(ParteDiaria.detalles))
            .order_by(ParteDiaria.fecha.desc(), ParteDiaria.id.desc())
        )
        if establecimiento_ids is not None:
            if not establecimiento_ids:
                return []
            stmt = stmt.where(ParteDiaria.id_establecimiento.in_(establecimiento_ids))
        if fecha is not None:
            stmt = stmt.where(ParteDiaria.fecha == fecha)
        if sin_movimiento is not None:
            stmt = stmt.where(ParteDiaria.sin_movimiento == sin_movimiento)
        return list(self._db.scalars(stmt).all())
