"""Repositorio de Dependientes (Protocol + SQLAlchemy)."""

from typing import Any, Protocol

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.dependientes.models import Dependiente


class DependientesRepositoryProtocol(Protocol):
    def get_by_id(self, dependiente_id: int) -> Any | None: ...
    def get_by_usuario_id(self, usuario_id: int) -> Any | None: ...
    def get_by_correo(self, correo: str) -> Any | None: ...
    def exists_persona(
        self, *, nombres: str, ap_paterno: str, ap_materno: str, ci: str
    ) -> bool: ...
    def create_dependiente(
        self,
        *,
        id_usuario: int,
        nombres: str,
        ap_paterno: str,
        ap_materno: str,
        ci: str,
        celular: str,
        correo: str,
        id_establecimiento: int,
    ) -> Any: ...
    def list_by_establecimientos(
        self, establecimiento_ids: list[int] | None = None
    ) -> list[Any]: ...


class SqlAlchemyDependientesRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_by_id(self, dependiente_id: int) -> Dependiente | None:
        return self._db.get(Dependiente, dependiente_id)

    def get_by_usuario_id(self, usuario_id: int) -> Dependiente | None:
        stmt = select(Dependiente).where(Dependiente.id_usuario == usuario_id)
        return self._db.scalar(stmt)

    def get_by_correo(self, correo: str) -> Dependiente | None:
        stmt = select(Dependiente).where(func.lower(Dependiente.correo) == correo.lower().strip())
        return self._db.scalar(stmt)

    def exists_persona(self, *, nombres: str, ap_paterno: str, ap_materno: str, ci: str) -> bool:
        stmt = select(Dependiente.id).where(
            func.lower(Dependiente.nombres) == nombres.lower().strip(),
            func.lower(Dependiente.ap_paterno) == ap_paterno.lower().strip(),
            func.lower(Dependiente.ap_materno) == ap_materno.lower().strip(),
            Dependiente.ci == ci.strip(),
        )
        return self._db.scalar(stmt) is not None

    def create_dependiente(
        self,
        *,
        id_usuario: int,
        nombres: str,
        ap_paterno: str,
        ap_materno: str,
        ci: str,
        celular: str,
        correo: str,
        id_establecimiento: int,
    ) -> Dependiente:
        dep = Dependiente(
            id_usuario=id_usuario,
            nombres=nombres.strip(),
            ap_paterno=ap_paterno.strip(),
            ap_materno=ap_materno.strip(),
            ci=ci.strip(),
            celular=celular.strip(),
            correo=correo.lower().strip(),
            id_establecimiento=id_establecimiento,
        )
        self._db.add(dep)
        self._db.commit()
        self._db.refresh(dep)
        return dep

    def list_by_establecimientos(
        self, establecimiento_ids: list[int] | None = None
    ) -> list[Dependiente]:
        stmt = select(Dependiente).order_by(Dependiente.id.desc())
        if establecimiento_ids is not None:
            if not establecimiento_ids:
                return []
            stmt = stmt.where(Dependiente.id_establecimiento.in_(establecimiento_ids))
        return list(self._db.scalars(stmt).all())
