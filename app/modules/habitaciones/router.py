"""Endpoints FastAPI para habitaciones y habitaciones por establecimiento."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.router import get_establecimientos_repository
from app.modules.habitaciones.repository import (
    HabitacionesRepositoryProtocol,
    SqlAlchemyHabitacionesRepository,
)
from app.modules.habitaciones.schemas import (
    HabitacionCreate,
    HabitacionEstablecimientoCreate,
    HabitacionEstablecimientoResponse,
    HabitacionResponse,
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
) -> HabitacionesService:
    return HabitacionesService(hab_repo=hab_repo, est_repo=est_repo, cat_repo=cat_repo)


@router.get("", response_model=list[HabitacionResponse])
def list_habitaciones(
    _user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.list_habitaciones()


@router.post("", response_model=HabitacionResponse, status_code=status.HTTP_201_CREATED)
def create_habitacion(
    payload: HabitacionCreate,
    _user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.create_habitacion(payload=payload)


@router.post(
    "/establecimiento/{establecimiento_id}",
    response_model=HabitacionEstablecimientoResponse,
    status_code=status.HTTP_201_CREATED,
)
def asignar_habitacion(
    establecimiento_id: int,
    payload: HabitacionEstablecimientoCreate,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN)),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.asignar_habitacion(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/establecimiento/{establecimiento_id}",
    response_model=list[HabitacionEstablecimientoResponse],
)
def list_habitaciones_establecimiento(
    establecimiento_id: int,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.ADMIN)),
    service: HabitacionesService = Depends(get_habitaciones_service),
):
    return service.list_habitaciones_establecimiento(
        establecimiento_id=establecimiento_id,
        current_user=current_user,
    )
