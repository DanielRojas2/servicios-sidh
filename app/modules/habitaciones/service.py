"""Servicio de habitaciones y asignación a establecimientos con control anti-BOLA."""

from typing import Any

from app.core.enums import EstadoEstablecimientoEnum, RolEnum
from app.core.exceptions import (
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
)
from app.core.rbac import CurrentUser
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.habitaciones.schemas import HabitacionCreate, HabitacionEstablecimientoCreate


class HabitacionesService:
    def __init__(
        self,
        hab_repo: HabitacionesRepositoryProtocol,
        est_repo: EstablecimientosRepositoryProtocol,
        cat_repo: CatalogosRepositoryProtocol,
    ):
        self._hab_repo = hab_repo
        self._est_repo = est_repo
        self._cat_repo = cat_repo

    def list_habitaciones(self) -> list[Any]:
        return self._hab_repo.list_habitaciones()

    def create_habitacion(self, *, payload: HabitacionCreate) -> Any:
        if self._cat_repo.get_tipo_habitacion(payload.id_tipohabitacion) is None:
            raise NotFoundError("El tipo de habitación especificado no existe.")
        return self._hab_repo.create_habitacion(
            descripcion=payload.descripcion,
            id_tipohabitacion=payload.id_tipohabitacion,
        )

    def _assert_establecimiento_access(
        self, *, establecimiento_id: int, current_user: CurrentUser
    ) -> Any:
        est = self._est_repo.get_establecimiento(establecimiento_id)
        if est is None:
            raise NotFoundError("Establecimiento no encontrado.")
        if current_user.rol == RolEnum.ADMIN:
            return est
        if current_user.rol == RolEnum.GERENTE_PROPIETARIO:
            gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
            if gerente is None or est.id_gerentepropietario != gerente.id:
                raise AuthorizationError("No tiene permisos sobre este establecimiento.")
            return est
        raise AuthorizationError("No tiene permisos para gestionar habitaciones.")

    def asignar_habitacion(
        self,
        *,
        establecimiento_id: int,
        payload: HabitacionEstablecimientoCreate,
        current_user: CurrentUser,
    ) -> Any:
        est = self._assert_establecimiento_access(
            establecimiento_id=establecimiento_id, current_user=current_user
        )
        if est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo los establecimientos aprobados pueden asignar habitaciones."
            )
        if self._hab_repo.get_habitacion(payload.id_habitacion) is None:
            raise NotFoundError("Habitación no encontrada.")
        if self._hab_repo.exists_habitacion_establecimiento(
            id_establecimiento=establecimiento_id, id_habitacion=payload.id_habitacion
        ):
            raise ConflictError("Esta habitación ya está asignada al establecimiento.")

        return self._hab_repo.create_habitacion_establecimiento(
            id_establecimiento=establecimiento_id,
            id_habitacion=payload.id_habitacion,
            nro_pieza=payload.nro_pieza,
            descripcion=payload.descripcion,
        )

    def list_habitaciones_establecimiento(
        self, *, establecimiento_id: int, current_user: CurrentUser
    ) -> list[Any]:
        self._assert_establecimiento_access(
            establecimiento_id=establecimiento_id, current_user=current_user
        )
        return self._hab_repo.list_by_establecimiento(establecimiento_id)
