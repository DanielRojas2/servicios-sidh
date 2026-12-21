"""Repositorio de GerentePropietario y Establecimiento (Protocol + SQLAlchemy)."""

from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.enums import EstadoEstablecimientoEnum
from app.modules.establecimientos.models import Establecimiento, GerentePropietario


class EstablecimientosRepositoryProtocol(Protocol):
    def get_gerente_by_id(self, gerente_id: int) -> Any | None: ...
    def get_gerente_by_usuario_id(self, usuario_id: int) -> Any | None: ...
    def get_gerente_by_correo(self, correo: str) -> Any | None: ...
    def exists_gerente_persona(
        self, *, nombres: str, ap_paterno: str, ap_materno: str, ci: str
    ) -> bool: ...
    def create_gerente(
        self,
        *,
        id_usuario: int,
        nombres: str,
        ap_paterno: str,
        ap_materno: str,
        ci: str,
        celular: str,
        correo: str,
    ) -> Any: ...
    def get_establecimiento(self, establecimiento_id: int) -> Any | None: ...
    def get_establecimiento_by_nombre(self, nombre: str) -> Any | None: ...
    def create_establecimiento(
        self,
        *,
        nombre: str,
        direccion: str,
        coordenadas: str,
        contacto: str | None,
        id_categoria: int,
        id_tipoestablecimiento: int,
        id_gerentepropietario: int,
        estado: EstadoEstablecimientoEnum = EstadoEstablecimientoEnum.PENDIENTE,
    ) -> Any: ...
    def save_establecimiento(self, establecimiento: Any) -> Any: ...
    def list_establecimientos(
        self,
        *,
        estado: EstadoEstablecimientoEnum | None = None,
        gerente_id: int | None = None,
    ) -> list[Any]: ...


class SqlAlchemyEstablecimientosRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_gerente_by_id(self, gerente_id: int) -> GerentePropietario | None:
        return self._db.get(GerentePropietario, gerente_id)

    def get_gerente_by_usuario_id(self, usuario_id: int) -> GerentePropietario | None:
        stmt = select(GerentePropietario).where(GerentePropietario.id_usuario == usuario_id)
        return self._db.scalar(stmt)

    def get_gerente_by_correo(self, correo: str) -> GerentePropietario | None:
        stmt = select(GerentePropietario).where(
            func.lower(GerentePropietario.correo) == correo.lower().strip()
        )
        return self._db.scalar(stmt)

    def exists_gerente_persona(
        self, *, nombres: str, ap_paterno: str, ap_materno: str, ci: str
    ) -> bool:
        stmt = select(GerentePropietario.id).where(
            func.lower(GerentePropietario.nombres) == nombres.lower().strip(),
            func.lower(GerentePropietario.ap_paterno) == ap_paterno.lower().strip(),
            func.lower(GerentePropietario.ap_materno) == ap_materno.lower().strip(),
            GerentePropietario.ci == ci.strip(),
        )
        return self._db.scalar(stmt) is not None

    def create_gerente(
        self,
        *,
        id_usuario: int,
        nombres: str,
        ap_paterno: str,
        ap_materno: str,
        ci: str,
        celular: str,
        correo: str,
    ) -> GerentePropietario:
        gerente = GerentePropietario(
            id_usuario=id_usuario,
            nombres=nombres.strip(),
            ap_paterno=ap_paterno.strip(),
            ap_materno=ap_materno.strip(),
            ci=ci.strip(),
            celular=celular.strip(),
            correo=correo.lower().strip(),
        )
        self._db.add(gerente)
        self._db.commit()
        self._db.refresh(gerente)
        return gerente

    def get_establecimiento(self, establecimiento_id: int) -> Establecimiento | None:
        stmt = (
            select(Establecimiento)
            .options(joinedload(Establecimiento.gerente))
            .where(Establecimiento.id == establecimiento_id)
        )
        return self._db.scalar(stmt)

    def get_establecimiento_by_nombre(self, nombre: str) -> Establecimiento | None:
        stmt = (
            select(Establecimiento)
            .options(joinedload(Establecimiento.gerente))
            .where(func.lower(Establecimiento.nombre) == nombre.lower().strip())
        )
        return self._db.scalar(stmt)

    def create_establecimiento(
        self,
        *,
        nombre: str,
        direccion: str,
        coordenadas: str,
        contacto: str | None,
        id_categoria: int,
        id_tipoestablecimiento: int,
        id_gerentepropietario: int,
        estado: EstadoEstablecimientoEnum = EstadoEstablecimientoEnum.PENDIENTE,
    ) -> Establecimiento:
        est = Establecimiento(
            nombre=nombre.strip(),
            direccion=direccion.strip(),
            coordenadas=coordenadas.strip(),
            contacto=contacto.strip() if contacto else None,
            id_categoria=id_categoria,
            id_tipoestablecimiento=id_tipoestablecimiento,
            id_gerentepropietario=id_gerentepropietario,
            estado=estado,
        )
        self._db.add(est)
        self._db.commit()
        self._db.refresh(est)
        return est

    def save_establecimiento(self, establecimiento: Establecimiento) -> Establecimiento:
        self._db.add(establecimiento)
        self._db.commit()
        self._db.refresh(establecimiento)
        return establecimiento

    def list_establecimientos(
        self,
        *,
        estado: EstadoEstablecimientoEnum | None = None,
        gerente_id: int | None = None,
    ) -> list[Establecimiento]:
        stmt = (
            select(Establecimiento)
            .options(joinedload(Establecimiento.gerente))
            .order_by(Establecimiento.id.desc())
        )
        if estado is not None:
            stmt = stmt.where(Establecimiento.estado == estado)
        if gerente_id is not None:
            stmt = stmt.where(Establecimiento.id_gerentepropietario == gerente_id)
        return list(self._db.scalars(stmt).all())
