"""Servicio de habitaciones por establecimiento con capacidad máxima, estado y anti-BOLA."""

from typing import Any

from app.core.enums import EstadoEstablecimientoEnum, EstadoHabitacionEnum, RolEnum
from app.core.exceptions import (
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
)
from app.core.rbac import CurrentUser
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.habitaciones.schemas import (
    HabitacionEstablecimientoCreate,
    HabitacionEstablecimientoLoteCreate,
    HabitacionEstablecimientoUpdate,
)


class HabitacionesService:
    def __init__(
        self,
        hab_repo: HabitacionesRepositoryProtocol,
        est_repo: EstablecimientosRepositoryProtocol,
        cat_repo: CatalogosRepositoryProtocol,
        dep_repo: DependientesRepositoryProtocol,
    ):
        self._hab_repo = hab_repo
        self._est_repo = est_repo
        self._cat_repo = cat_repo
        self._dep_repo = dep_repo

    def _assert_establecimiento_access(
        self, *, establecimiento_id: int, current_user: CurrentUser, allow_dependiente: bool = False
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
        if allow_dependiente and current_user.rol == RolEnum.DEPENDIENTE:
            dep = self._dep_repo.get_by_usuario_id(current_user.id)
            if dep is None or dep.id_establecimiento != establecimiento_id:
                raise AuthorizationError("No tiene permisos sobre este establecimiento.")
            return est
        raise AuthorizationError("No tiene permisos para gestionar habitaciones.")

    def registrar_habitacion(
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
                "Solo los establecimientos aprobados pueden registrar habitaciones."
            )
        if self._cat_repo.get_tipo_habitacion(payload.id_tipohabitacion) is None:
            raise NotFoundError("El tipo de habitación especificado no existe.")
        if self._hab_repo.exists_nro_pieza(
            id_establecimiento=establecimiento_id, nro_pieza=payload.nro_pieza
        ):
            raise ConflictError(
                f"Ya existe una habitación con el número de pieza '{payload.nro_pieza}' "
                "en este establecimiento."
            )

        return self._hab_repo.create_habitacion_establecimiento(
            id_establecimiento=establecimiento_id,
            id_tipohabitacion=payload.id_tipohabitacion,
            nro_pieza=payload.nro_pieza,
            capacidad_maxima=payload.capacidad_maxima,
            descripcion=payload.descripcion,
        )

    def registrar_lote(
        self,
        *,
        establecimiento_id: int,
        payload: HabitacionEstablecimientoLoteCreate,
        current_user: CurrentUser,
    ) -> list[Any]:
        est = self._assert_establecimiento_access(
            establecimiento_id=establecimiento_id, current_user=current_user
        )
        if est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo los establecimientos aprobados pueden registrar habitaciones."
            )
        if self._cat_repo.get_tipo_habitacion(payload.id_tipohabitacion) is None:
            raise NotFoundError("El tipo de habitación especificado no existe.")

        duplicadas = [
            nro
            for nro in payload.nros_pieza
            if self._hab_repo.exists_nro_pieza(id_establecimiento=establecimiento_id, nro_pieza=nro)
        ]
        if duplicadas:
            raise ConflictError(
                f"Los siguientes números de pieza ya existen en el establecimiento: "
                f"{', '.join(duplicadas)}."
            )

        return self._hab_repo.create_lote(
            id_establecimiento=establecimiento_id,
            id_tipohabitacion=payload.id_tipohabitacion,
            nros_pieza=payload.nros_pieza,
            capacidad_maxima=payload.capacidad_maxima,
            descripcion=payload.descripcion,
        )

    def list_habitaciones_establecimiento(
        self,
        *,
        establecimiento_id: int,
        current_user: CurrentUser,
        estado: EstadoHabitacionEnum | None = None,
    ) -> list[Any]:
        self._assert_establecimiento_access(
            establecimiento_id=establecimiento_id,
            current_user=current_user,
            allow_dependiente=True,
        )
        return self._hab_repo.list_by_establecimiento(establecimiento_id, estado=estado)

    def update_habitacion(
        self,
        *,
        habitacion_id: int,
        payload: HabitacionEstablecimientoUpdate,
        current_user: CurrentUser,
    ) -> Any:
        hab = self._hab_repo.get_habitacion_establecimiento(habitacion_id)
        if hab is None:
            raise NotFoundError("Habitación no encontrada.")
        self._assert_establecimiento_access(
            establecimiento_id=hab.id_establecimiento, current_user=current_user
        )

        if payload.id_tipohabitacion is not None:
            if self._cat_repo.get_tipo_habitacion(payload.id_tipohabitacion) is None:
                raise NotFoundError("El tipo de habitación especificado no existe.")
            hab.id_tipohabitacion = payload.id_tipohabitacion

        if payload.nro_pieza is not None:
            if self._hab_repo.exists_nro_pieza(
                id_establecimiento=hab.id_establecimiento,
                nro_pieza=payload.nro_pieza,
                exclude_id=hab.id,
            ):
                raise ConflictError(
                    f"Ya existe otra habitación con el número de pieza '{payload.nro_pieza}'."
                )
            hab.nro_pieza = payload.nro_pieza

        if payload.capacidad_maxima is not None:
            if payload.capacidad_maxima < hab.ocupantes_actuales:
                raise BusinessRuleError(
                    f"La capacidad máxima ({payload.capacidad_maxima}) no puede ser menor "
                    f"a los ocupantes actuales ({hab.ocupantes_actuales})."
                )
            hab.capacidad_maxima = payload.capacidad_maxima

        if payload.estado is not None:
            hab.estado = payload.estado
            if payload.estado == EstadoHabitacionEnum.LIBRE:
                hab.ocupantes_actuales = 0

        if payload.descripcion is not None:
            hab.descripcion = payload.descripcion.strip() or None

        return self._hab_repo.save_habitacion_establecimiento(hab)

    def delete_habitacion(self, *, habitacion_id: int, current_user: CurrentUser) -> None:
        hab = self._hab_repo.get_habitacion_establecimiento(habitacion_id)
        if hab is None:
            raise NotFoundError("Habitación no encontrada.")
        self._assert_establecimiento_access(
            establecimiento_id=hab.id_establecimiento, current_user=current_user
        )
        if hab.estado == EstadoHabitacionEnum.OCUPADA:
            raise BusinessRuleError(
                "No se puede eliminar una habitación que se encuentra actualmente OCUPADA."
            )
        self._hab_repo.delete_habitacion_establecimiento(hab)
