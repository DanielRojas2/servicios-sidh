"""Repositorio de Estadísticas Hoteleras (Protocol + SQLAlchemy)."""

from datetime import UTC, datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.estadisticas_hoteleras.models import EstadisticaHotelera


class EstadisticasRepositoryProtocol(Protocol):
    def get_by_id(self, estadistica_id: int) -> Any | None: ...
    def get_by_establecimiento_y_periodo(
        self, *, id_establecimiento: int, anio: int, mes: int
    ) -> Any | None: ...
    def exists_respaldo_sha256(self, sha256: str) -> bool: ...
    def create_estadistica(self, **kwargs: Any) -> Any: ...
    def save_estadistica(self, estadistica: Any) -> Any: ...
    def list_estadisticas(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[Any]: ...


class SqlAlchemyEstadisticasRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_by_id(self, estadistica_id: int) -> EstadisticaHotelera | None:
        return self._db.get(EstadisticaHotelera, estadistica_id)

    def get_by_establecimiento_y_periodo(
        self, *, id_establecimiento: int, anio: int, mes: int
    ) -> EstadisticaHotelera | None:
        stmt = select(EstadisticaHotelera).where(
            EstadisticaHotelera.id_establecimiento == id_establecimiento,
            EstadisticaHotelera.anio == anio,
            EstadisticaHotelera.mes == mes,
        )
        return self._db.scalar(stmt)

    def exists_respaldo_sha256(self, sha256: str) -> bool:
        stmt = select(EstadisticaHotelera.id).where(EstadisticaHotelera.respaldo_sha256 == sha256)
        return self._db.scalar(stmt) is not None

    def create_estadistica(self, **kwargs: Any) -> EstadisticaHotelera:
        item = EstadisticaHotelera(**kwargs)
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item

    def save_estadistica(self, estadistica: EstadisticaHotelera) -> EstadisticaHotelera:
        estadistica.actualizado_en = datetime.now(UTC)
        self._db.add(estadistica)
        self._db.commit()
        self._db.refresh(estadistica)
        return estadistica

    def list_estadisticas(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[EstadisticaHotelera]:
        stmt = select(EstadisticaHotelera).order_by(
            EstadisticaHotelera.anio.desc(),
            EstadisticaHotelera.mes.desc(),
            EstadisticaHotelera.id.desc(),
        )
        if establecimiento_ids is not None:
            if not establecimiento_ids:
                return []
            stmt = stmt.where(EstadisticaHotelera.id_establecimiento.in_(establecimiento_ids))
        if anio is not None:
            stmt = stmt.where(EstadisticaHotelera.anio == anio)
        if mes is not None:
            stmt = stmt.where(EstadisticaHotelera.mes == mes)
        return list(self._db.scalars(stmt).all())
