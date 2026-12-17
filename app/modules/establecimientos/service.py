"""Servicio de gestión de establecimientos con aislamiento anti-BOLA."""

from typing import Any

from app.core.enums import EstadoEstablecimientoEnum, RolEnum
from app.core.exceptions import AuthorizationError, ConflictError, NotFoundError
from app.core.rbac import CurrentUser
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.service import validate_categoria_para_tipo_establecimiento
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.schemas import (
    EstablecimientoAdicionalCreate,
    EstablecimientoUpdate,
)


class EstablecimientosService:
    def __init__(
        self,
        est_repo: EstablecimientosRepositoryProtocol,
        cat_repo: CatalogosRepositoryProtocol,
        audit_repo: AuditoriaRepositoryProtocol,
    ):
        self._est_repo = est_repo
        self._cat_repo = cat_repo
        self._audit_repo = audit_repo

    def list_establecimientos(
        self,
        *,
        current_user: CurrentUser,
        estado: EstadoEstablecimientoEnum | None = None,
    ) -> list[Any]:
        if current_user.rol == RolEnum.ADMIN:
            return self._est_repo.list_establecimientos(estado=estado)
        gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
        if gerente is None:
            raise NotFoundError("Perfil de gerente/propietario no encontrado.")
        return self._est_repo.list_establecimientos(estado=estado, gerente_id=gerente.id)

    def get_establecimiento(self, *, establecimiento_id: int, current_user: CurrentUser) -> Any:
        est = self._est_repo.get_establecimiento(establecimiento_id)
        if est is None:
            raise NotFoundError("Establecimiento no encontrado.")
        if current_user.rol != RolEnum.ADMIN:
            gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
            if gerente is None or est.id_gerentepropietario != gerente.id:
                raise AuthorizationError("No tiene acceso a este establecimiento.")
        return est

    def update_establecimiento(
        self,
        *,
        establecimiento_id: int,
        payload: EstablecimientoUpdate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        est = self.get_establecimiento(
            establecimiento_id=establecimiento_id, current_user=current_user
        )
        if payload.nombre and payload.nombre.lower() != est.nombre.lower():
            if self._est_repo.get_establecimiento_by_nombre(payload.nombre) is not None:
                raise ConflictError("Ya existe un establecimiento con ese nombre.")
            est.nombre = payload.nombre

        new_cat_id = payload.id_categoria or est.id_categoria
        new_tipo_id = payload.id_tipoestablecimiento or est.id_tipoestablecimiento
        categoria = self._cat_repo.get_categoria(new_cat_id)
        tipo = self._cat_repo.get_tipo_establecimiento(new_tipo_id)
        if categoria is None:
            raise NotFoundError("Categoría no encontrada.")
        if tipo is None:
            raise NotFoundError("Tipo de establecimiento no encontrado.")
        validate_categoria_para_tipo_establecimiento(
            categoria_nombre=categoria.categoria,
            tipo_establecimiento_nombre=tipo.tipo_establecimiento,
        )

        est.id_categoria = new_cat_id
        est.id_tipoestablecimiento = new_tipo_id
        if payload.direccion is not None:
            est.direccion = payload.direccion
        if payload.coordenadas is not None:
            est.coordenadas = payload.coordenadas
        if payload.contacto is not None:
            est.contacto = payload.contacto

        updated = self._est_repo.save_establecimiento(est)
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="ESTABLECIMIENTO_ACTUALIZADO",
            entidad="Establecimiento",
            entidad_id=str(updated.id),
            ip_origen=ip_origen,
        )
        return updated

    def solicitar_establecimiento_adicional(
        self,
        *,
        payload: EstablecimientoAdicionalCreate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
        if gerente is None:
            raise NotFoundError("Perfil de gerente/propietario no encontrado.")
        if self._est_repo.get_establecimiento_by_nombre(payload.nombre) is not None:
            raise ConflictError("Ya existe un establecimiento registrado con ese nombre.")

        categoria = self._cat_repo.get_categoria(payload.id_categoria)
        tipo = self._cat_repo.get_tipo_establecimiento(payload.id_tipoestablecimiento)
        if categoria is None:
            raise NotFoundError("Categoría no encontrada.")
        if tipo is None:
            raise NotFoundError("Tipo de establecimiento no encontrado.")

        validate_categoria_para_tipo_establecimiento(
            categoria_nombre=categoria.categoria,
            tipo_establecimiento_nombre=tipo.tipo_establecimiento,
        )

        est = self._est_repo.create_establecimiento(
            nombre=payload.nombre,
            direccion=payload.direccion,
            coordenadas=payload.coordenadas,
            contacto=payload.contacto,
            id_categoria=payload.id_categoria,
            id_tipoestablecimiento=payload.id_tipoestablecimiento,
            id_gerentepropietario=gerente.id,
            estado=EstadoEstablecimientoEnum.PENDIENTE,
        )
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="ESTABLECIMIENTO_ADICIONAL_SOLICITADO",
            entidad="Establecimiento",
            entidad_id=str(est.id),
            ip_origen=ip_origen,
        )
        return est
