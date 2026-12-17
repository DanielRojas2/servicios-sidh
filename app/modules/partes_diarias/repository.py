"""Repositorio de Partes Diarias (Protocol + SQLAlchemy)."""

from datetime import date, time
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import EstadoCivilEnum
from app.modules.habitaciones.models import HabitacionEstablecimiento
from app.modules.partes_diarias.models import ParteDiaria


class PartesDiariasRepositoryProtocol(Protocol):
    def get_by_id(self, parte_id: int) -> Any | None: ...
    def create_parte(
        self,
        *,
        nombre_completo: str,
        procedencia: str | None,
        nro_ci_pasaporte: str,
        edad: int,
        estado_civil: EstadoCivilEnum,
        id_habitacionestablecimiento: int,
        id_nacionalidad: int,
        id_profesion: int,
        fecha_ingreso: date,
        hora_ingreso: time,
        registrado_por: int,
    ) -> Any: ...
    def save_parte(self, parte: Any) -> Any: ...
    def list_partes(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        fecha_ingreso: date | None = None,
        id_nacionalidad: int | None = None,
        procedencia: str | None = None,
    ) -> list[Any]: ...


class SqlAlchemyPartesDiariasRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_by_id(self, parte_id: int) -> ParteDiaria | None:
        return self._db.get(ParteDiaria, parte_id)

    def create_parte(
        self,
        *,
        nombre_completo: str,
        procedencia: str | None,
        nro_ci_pasaporte: str,
        edad: int,
        estado_civil: EstadoCivilEnum,
        id_habitacionestablecimiento: int,
        id_nacionalidad: int,
        id_profesion: int,
        fecha_ingreso: date,
        hora_ingreso: time,
        registrado_por: int,
    ) -> ParteDiaria:
        parte = ParteDiaria(
            nombre_completo=nombre_completo,
            procedencia=procedencia,
            nro_ci_pasaporte=nro_ci_pasaporte,
            edad=edad,
            estado_civil=estado_civil,
            id_habitacionestablecimiento=id_habitacionestablecimiento,
            id_nacionalidad=id_nacionalidad,
            id_profesion=id_profesion,
            fecha_ingreso=fecha_ingreso,
            hora_ingreso=hora_ingreso,
            registrado_por=registrado_por,
        )
        self._db.add(parte)
        self._db.commit()
        self._db.refresh(parte)
        return parte

    def save_parte(self, parte: ParteDiaria) -> ParteDiaria:
        self._db.add(parte)
        self._db.commit()
        self._db.refresh(parte)
        return parte

    def list_partes(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        fecha_ingreso: date | None = None,
        id_nacionalidad: int | None = None,
        procedencia: str | None = None,
    ) -> list[ParteDiaria]:
        stmt = select(ParteDiaria).order_by(
            ParteDiaria.fecha_ingreso.desc(), ParteDiaria.hora_ingreso.desc()
        )
        if establecimiento_ids is not None:
            if not establecimiento_ids:
                return []
            stmt = stmt.join(
                HabitacionEstablecimiento,
                ParteDiaria.id_habitacionestablecimiento == HabitacionEstablecimiento.id,
            ).where(HabitacionEstablecimiento.id_establecimiento.in_(establecimiento_ids))
        if fecha_ingreso is not None:
            stmt = stmt.where(ParteDiaria.fecha_ingreso == fecha_ingreso)
        if id_nacionalidad is not None:
            stmt = stmt.where(ParteDiaria.id_nacionalidad == id_nacionalidad)
        if procedencia is not None:
            stmt = stmt.where(ParteDiaria.procedencia == procedencia)
        return list(self._db.scalars(stmt).all())
