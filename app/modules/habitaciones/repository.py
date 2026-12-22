"""Repositorio de habitaciones por establecimiento (Protocol + SQLAlchemy)."""

from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import EstadoHabitacionEnum
from app.modules.habitaciones.models import HabitacionEstablecimiento


class HabitacionesRepositoryProtocol(Protocol):
    def get_habitacion_establecimiento(self, hab_est_id: int) -> Any | None: ...
    def exists_nro_pieza(
        self, *, id_establecimiento: int, nro_pieza: str, exclude_id: int | None = None
    ) -> bool: ...
    def create_habitacion_establecimiento(
        self,
        *,
        id_establecimiento: int,
        id_tipohabitacion: int,
        nro_pieza: str,
        capacidad_maxima: int,
        descripcion: str | None,
    ) -> Any: ...
    def create_lote(
        self,
        *,
        id_establecimiento: int,
        id_tipohabitacion: int,
        nros_pieza: list[str],
        capacidad_maxima: int,
        descripcion: str | None,
    ) -> list[Any]: ...
    def save_habitacion_establecimiento(self, hab_est: Any) -> Any: ...
    def delete_habitacion_establecimiento(self, hab_est: Any) -> None: ...
    def list_by_establecimiento(
        self, id_establecimiento: int, *, estado: EstadoHabitacionEnum | None = None
    ) -> list[Any]: ...


class SqlAlchemyHabitacionesRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_habitacion_establecimiento(self, hab_est_id: int) -> HabitacionEstablecimiento | None:
        stmt = (
            select(HabitacionEstablecimiento)
            .options(joinedload(HabitacionEstablecimiento.tipo_habitacion))
            .where(HabitacionEstablecimiento.id == hab_est_id)
        )
        return self._db.scalar(stmt)

    def exists_nro_pieza(
        self, *, id_establecimiento: int, nro_pieza: str, exclude_id: int | None = None
    ) -> bool:
        stmt = select(HabitacionEstablecimiento.id).where(
            HabitacionEstablecimiento.id_establecimiento == id_establecimiento,
            func.lower(HabitacionEstablecimiento.nro_pieza) == nro_pieza.lower().strip(),
        )
        if exclude_id is not None:
            stmt = stmt.where(HabitacionEstablecimiento.id != exclude_id)
        return self._db.scalar(stmt) is not None

    def create_habitacion_establecimiento(
        self,
        *,
        id_establecimiento: int,
        id_tipohabitacion: int,
        nro_pieza: str,
        capacidad_maxima: int,
        descripcion: str | None,
    ) -> HabitacionEstablecimiento:
        item = HabitacionEstablecimiento(
            id_establecimiento=id_establecimiento,
            id_tipohabitacion=id_tipohabitacion,
            nro_pieza=nro_pieza.strip(),
            capacidad_maxima=capacidad_maxima,
            ocupantes_actuales=0,
            estado=EstadoHabitacionEnum.LIBRE,
            descripcion=descripcion.strip() if descripcion else None,
        )
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item

    def create_lote(
        self,
        *,
        id_establecimiento: int,
        id_tipohabitacion: int,
        nros_pieza: list[str],
        capacidad_maxima: int,
        descripcion: str | None,
    ) -> list[HabitacionEstablecimiento]:
        desc = descripcion.strip() if descripcion else None
        items = [
            HabitacionEstablecimiento(
                id_establecimiento=id_establecimiento,
                id_tipohabitacion=id_tipohabitacion,
                nro_pieza=nro.strip(),
                capacidad_maxima=capacidad_maxima,
                ocupantes_actuales=0,
                estado=EstadoHabitacionEnum.LIBRE,
                descripcion=desc,
            )
            for nro in nros_pieza
        ]
        self._db.add_all(items)
        self._db.commit()
        for item in items:
            self._db.refresh(item)
        return items

    def save_habitacion_establecimiento(
        self, hab_est: HabitacionEstablecimiento
    ) -> HabitacionEstablecimiento:
        self._db.add(hab_est)
        self._db.commit()
        self._db.refresh(hab_est)
        return hab_est

    def delete_habitacion_establecimiento(self, hab_est: HabitacionEstablecimiento) -> None:
        self._db.delete(hab_est)
        self._db.commit()

    def list_by_establecimiento(
        self, id_establecimiento: int, *, estado: EstadoHabitacionEnum | None = None
    ) -> list[HabitacionEstablecimiento]:
        stmt = (
            select(HabitacionEstablecimiento)
            .options(joinedload(HabitacionEstablecimiento.tipo_habitacion))
            .where(HabitacionEstablecimiento.id_establecimiento == id_establecimiento)
            .order_by(HabitacionEstablecimiento.nro_pieza, HabitacionEstablecimiento.id)
        )
        if estado is not None:
            stmt = stmt.where(HabitacionEstablecimiento.estado == estado)
        return list(self._db.scalars(stmt).all())
