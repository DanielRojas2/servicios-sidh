"""Endpoints FastAPI para gestión de habitaciones por establecimiento (individual y en lote)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import EstadoHabitacionEnum, RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.dependientes.router import get_dependientes_repository
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.router import get_establecimientos_repository
from app.modules.habitaciones.repository import (
    HabitacionesRepositoryProtocol,
    SqlAlchemyHabitacionesRepository,
)
from app.modules.habitaciones.schemas import (
    HabitacionEstablecimientoCreate,
    HabitacionEstablecimientoLoteCreate,
    HabitacionEstablecimientoResponse,
    HabitacionEstablecimientoUpdate,
)
from app.modules.habitaciones.service import HabitacionesService

router = APIRouter(prefix="/habitaciones", tags=["Habitaciones"])


def get_habitaciones_repository(
    db: Session = Depends(get_db),
) -> HabitacionesRepositoryProtocol:
    return SqlAlchemyHabitacionesRepository(db)


def get_habitaciones_service(
    hab_repo: HabitacionesRepositoryProtocol = Depends(get_habitaciones_repository),
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    cat_repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
    dep_repo: DependientesRepositoryProtocol = Depends(get_dependientes_repository),
) -> HabitacionesService:
    return HabitacionesService(
        hab_repo=hab_repo, est_repo=est_repo, cat_repo=cat_repo, dep_repo=dep_repo
    )


@router.post(
    "/establecimiento/{establecimiento_id}",
    response_model=HabitacionEstablecimientoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar una habitación en un establecimiento",
)
def registrar_habitacion(
    establecimiento_id: int,
    payload: HabitacionEstablecimientoCreate,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN)),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.registrar_habitacion(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
    )


@router.post(
    "/establecimiento/{establecimiento_id}/lote",
    response_model=list[HabitacionEstablecimientoResponse],
    status_code=status.HTTP_201_CREATED,
    summary="Registrar múltiples habitaciones de un mismo tipo en lote (ej. 101, 102, 103)",
)
def registrar_lote(
    establecimiento_id: int,
    payload: HabitacionEstablecimientoLoteCreate,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN)),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.registrar_lote(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/establecimiento/{establecimiento_id}",
    response_model=list[HabitacionEstablecimientoResponse],
    summary="Listar habitaciones de un establecimiento (filtrable por estado LIBRE/OCUPADA)",
)
def list_habitaciones_establecimiento(
    establecimiento_id: int,
    estado: EstadoHabitacionEnum | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN, RolEnum.DEPENDIENTE)
    ),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.list_habitaciones_establecimiento(
        establecimiento_id=establecimiento_id,
        current_user=current_user,
        estado=estado,
    )


@router.patch(
    "/{habitacion_id}",
    response_model=HabitacionEstablecimientoResponse,
    summary="Actualizar número de pieza, tipo o descripción de una habitación",
)
def update_habitacion(
    habitacion_id: int,
    payload: HabitacionEstablecimientoUpdate,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN)),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.update_habitacion(
        habitacion_id=habitacion_id,
        payload=payload,
        current_user=current_user,
    )


@router.delete(
    "/{habitacion_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Eliminar una habitación del establecimiento",
)
def delete_habitacion(
    habitacion_id: int,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN)),
    service: HabitacionesService = Depends(get_habitaciones_service),
) -> None:
    service.delete_habitacion(habitacion_id=habitacion_id, current_user=current_user)
