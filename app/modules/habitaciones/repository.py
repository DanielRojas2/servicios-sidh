"""Repositorio de habitaciones (Protocol + SQLAlchemy)."""

from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.habitaciones.models import Habitacion, HabitacionEstablecimiento


class HabitacionesRepositoryProtocol(Protocol):
    def get_habitacion(self, habitacion_id: int) -> Any | None: ...
    def list_habitaciones(self) -> list[Any]: ...
    def create_habitacion(self, *, descripcion: str, id_tipohabitacion: int) -> Any: ...
    def get_habitacion_establecimiento(self, hab_est_id: int) -> Any | None: ...
    def exists_habitacion_establecimiento(
        self, *, id_establecimiento: int, id_habitacion: int
    ) -> bool: ...
    def create_habitacion_establecimiento(
        self,
        *,
        id_establecimiento: int,
        id_habitacion: int,
        nro_pieza: str | None,
        descripcion: str | None,
    ) -> Any: ...
    def list_by_establecimiento(self, id_establecimiento: int) -> list[Any]: ...


class SqlAlchemyHabitacionesRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_habitacion(self, habitacion_id: int) -> Habitacion | None:
        return self._db.get(Habitacion, habitacion_id)

    def list_habitaciones(self) -> list[Habitacion]:
        return list(self._db.scalars(select(Habitacion).order_by(Habitacion.id)).all())

    def create_habitacion(self, *, descripcion: str, id_tipohabitacion: int) -> Habitacion:
        hab = Habitacion(descripcion=descripcion.strip(), id_tipohabitacion=id_tipohabitacion)
        self._db.add(hab)
        self._db.commit()
        self._db.refresh(hab)
        return hab

    def get_habitacion_establecimiento(self, hab_est_id: int) -> HabitacionEstablecimiento | None:
        return self._db.get(HabitacionEstablecimiento, hab_est_id)

    def exists_habitacion_establecimiento(
        self, *, id_establecimiento: int, id_habitacion: int
    ) -> bool:
        stmt = select(HabitacionEstablecimiento.id).where(
            HabitacionEstablecimiento.id_establecimiento == id_establecimiento,
            HabitacionEstablecimiento.id_habitacion == id_habitacion,
        )
        return self._db.scalar(stmt) is not None

    def create_habitacion_establecimiento(
        self,
        *,
        id_establecimiento: int,
        id_habitacion: int,
        nro_pieza: str | None,
        descripcion: str | None,
    ) -> HabitacionEstablecimiento:
        item = HabitacionEstablecimiento(
            id_establecimiento=id_establecimiento,
            id_habitacion=id_habitacion,
            nro_pieza=nro_pieza.strip() if nro_pieza else None,
            descripcion=descripcion.strip() if descripcion else None,
        )
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item

    def list_by_establecimiento(self, id_establecimiento: int) -> list[HabitacionEstablecimiento]:
        stmt = (
            select(HabitacionEstablecimiento)
            .where(HabitacionEstablecimiento.id_establecimiento == id_establecimiento)
            .order_by(HabitacionEstablecimiento.id)
        )
        return list(self._db.scalars(stmt).all())
