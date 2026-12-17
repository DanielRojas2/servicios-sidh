"""Repositorio de catálogos (Protocol + SQLAlchemy)."""

from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.catalogos.models import (
    Categoria,
    Nacionalidad,
    Profesion,
    TipoEstablecimiento,
    TipoHabitacion,
)


class CatalogosRepositoryProtocol(Protocol):
    def list_categorias(self) -> list[Any]: ...
    def get_categoria(self, categoria_id: int) -> Any | None: ...
    def list_tipos_establecimiento(self) -> list[Any]: ...
    def get_tipo_establecimiento(self, tipo_id: int) -> Any | None: ...
    def list_nacionalidades(self) -> list[Any]: ...
    def get_nacionalidad(self, nacionalidad_id: int) -> Any | None: ...
    def get_nacionalidad_by_nombre_or_code(self, nombre: str, codificacion: str) -> Any | None: ...
    def create_nacionalidad(self, *, nacionalidad: str, codificacion: str) -> Any: ...
    def list_profesiones(self) -> list[Any]: ...
    def get_profesion(self, profesion_id: int) -> Any | None: ...
    def get_profesion_by_nombre(self, profesion: str) -> Any | None: ...
    def create_profesion(self, *, profesion: str) -> Any: ...
    def list_tipos_habitacion(self) -> list[Any]: ...
    def get_tipo_habitacion(self, tipo_id: int) -> Any | None: ...
    def get_tipo_habitacion_by_nombre(self, tipo_habitacion: str) -> Any | None: ...
    def create_tipo_habitacion(self, *, tipo_habitacion: str, descripcion: str | None) -> Any: ...


class SqlAlchemyCatalogosRepository:
    def __init__(self, db: Session):
        self._db = db

    def list_categorias(self) -> list[Categoria]:
        return list(self._db.scalars(select(Categoria).order_by(Categoria.id)).all())

    def get_categoria(self, categoria_id: int) -> Categoria | None:
        return self._db.get(Categoria, categoria_id)

    def list_tipos_establecimiento(self) -> list[TipoEstablecimiento]:
        return list(
            self._db.scalars(select(TipoEstablecimiento).order_by(TipoEstablecimiento.id)).all()
        )

    def get_tipo_establecimiento(self, tipo_id: int) -> TipoEstablecimiento | None:
        return self._db.get(TipoEstablecimiento, tipo_id)

    def list_nacionalidades(self) -> list[Nacionalidad]:
        return list(
            self._db.scalars(select(Nacionalidad).order_by(Nacionalidad.nacionalidad)).all()
        )

    def get_nacionalidad(self, nacionalidad_id: int) -> Nacionalidad | None:
        return self._db.get(Nacionalidad, nacionalidad_id)

    def get_nacionalidad_by_nombre_or_code(
        self, nombre: str, codificacion: str
    ) -> Nacionalidad | None:
        stmt = select(Nacionalidad).where(
            (func.lower(Nacionalidad.nacionalidad) == nombre.lower())
            | (func.upper(Nacionalidad.codificacion) == codificacion.upper())
        )
        return self._db.scalar(stmt)

    def create_nacionalidad(self, *, nacionalidad: str, codificacion: str) -> Nacionalidad:
        item = Nacionalidad(nacionalidad=nacionalidad, codificacion=codificacion.upper())
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item

    def list_profesiones(self) -> list[Profesion]:
        return list(self._db.scalars(select(Profesion).order_by(Profesion.profesion)).all())

    def get_profesion(self, profesion_id: int) -> Profesion | None:
        return self._db.get(Profesion, profesion_id)

    def get_profesion_by_nombre(self, profesion: str) -> Profesion | None:
        stmt = select(Profesion).where(func.lower(Profesion.profesion) == profesion.lower())
        return self._db.scalar(stmt)

    def create_profesion(self, *, profesion: str) -> Profesion:
        item = Profesion(profesion=profesion)
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item

    def list_tipos_habitacion(self) -> list[TipoHabitacion]:
        return list(self._db.scalars(select(TipoHabitacion).order_by(TipoHabitacion.id)).all())

    def get_tipo_habitacion(self, tipo_id: int) -> TipoHabitacion | None:
        return self._db.get(TipoHabitacion, tipo_id)

    def get_tipo_habitacion_by_nombre(self, tipo_habitacion: str) -> TipoHabitacion | None:
        stmt = select(TipoHabitacion).where(
            func.lower(TipoHabitacion.tipo_habitacion) == tipo_habitacion.lower()
        )
        return self._db.scalar(stmt)

    def create_tipo_habitacion(
        self, *, tipo_habitacion: str, descripcion: str | None
    ) -> TipoHabitacion:
        item = TipoHabitacion(tipo_habitacion=tipo_habitacion, descripcion=descripcion)
        self._db.add(item)
        self._db.commit()
        self._db.refresh(item)
        return item
