"""Endpoints FastAPI para establecimientos."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import EstadoEstablecimientoEnum, RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.router import get_auditoria_repository
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.establecimientos.repository import (
    EstablecimientosRepositoryProtocol,
    SqlAlchemyEstablecimientosRepository,
)
from app.modules.establecimientos.schemas import (
    EstablecimientoAdicionalCreate,
    EstablecimientoResponse,
    EstablecimientoUpdate,
)
from app.modules.establecimientos.service import EstablecimientosService

router = APIRouter(prefix="/establecimientos", tags=["Establecimientos"])


def get_establecimientos_repository(
    db: Session = Depends(get_db),
) -> EstablecimientosRepositoryProtocol:
    return SqlAlchemyEstablecimientosRepository(db)


def get_establecimientos_service(
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    cat_repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
) -> EstablecimientosService:
    return EstablecimientosService(est_repo=est_repo, cat_repo=cat_repo, audit_repo=audit_repo)


@router.get("", response_model=list[EstablecimientoResponse])
def list_establecimientos(
    estado: EstadoEstablecimientoEnum | None = None,
    current_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: EstablecimientosService = Depends(get_establecimientos_service),
):
    return service.list_establecimientos(current_user=current_user, estado=estado)


@router.get("/{establecimiento_id}", response_model=EstablecimientoResponse)
def get_establecimiento(
    establecimiento_id: int,
    current_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: EstablecimientosService = Depends(get_establecimientos_service),
):
    return service.get_establecimiento(
        establecimiento_id=establecimiento_id, current_user=current_user
    )


@router.patch("/{establecimiento_id}", response_model=EstablecimientoResponse)
def update_establecimiento(
    establecimiento_id: int,
    payload: EstablecimientoUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO)),
    service: EstablecimientosService = Depends(get_establecimientos_service),
):
    ip = request.client.host if request.client else None
    return service.update_establecimiento(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
        ip_origen=ip,
    )


@router.post(
    "/solicitar-adicional",
    response_model=EstablecimientoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Solicitar registro de establecimiento adicional para un gerente activo",
)
def solicitar_adicional(
    payload: EstablecimientoAdicionalCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO)),
    service: EstablecimientosService = Depends(get_establecimientos_service),
):
    ip = request.client.host if request.client else None
    return service.solicitar_establecimiento_adicional(
        payload=payload, current_user=current_user, ip_origen=ip
    )
