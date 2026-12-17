"""Endpoints FastAPI para gestión de Dependientes."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import RolEnum
from app.core.rbac import CurrentUser, get_auth_repository, require_roles
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.repository import AuthRepositoryProtocol
from app.modules.auth.router import get_auditoria_repository
from app.modules.dependientes.repository import (
    DependientesRepositoryProtocol,
    SqlAlchemyDependientesRepository,
)
from app.modules.dependientes.schemas import (
    DependienteCreate,
    DependienteEstadoUpdate,
    DependienteResponse,
)
from app.modules.dependientes.service import DependientesService
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.router import get_establecimientos_repository

router = APIRouter(prefix="/dependientes", tags=["Dependientes"])


def get_dependientes_repository(
    db: Session = Depends(get_db),
) -> DependientesRepositoryProtocol:
    return SqlAlchemyDependientesRepository(db)


def get_dependientes_service(
    dep_repo: DependientesRepositoryProtocol = Depends(get_dependientes_repository),
    auth_repo: AuthRepositoryProtocol = Depends(get_auth_repository),
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
) -> DependientesService:
    return DependientesService(
        dep_repo=dep_repo,
        auth_repo=auth_repo,
        est_repo=est_repo,
        audit_repo=audit_repo,
    )


@router.post(
    "",
    response_model=DependienteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Habilitar un nuevo dependiente para el establecimiento del Gerente/Propietario",
)
def crear_dependiente(
    payload: DependienteCreate,
    request: Request,
    current_user: CurrentUser = Depends(require_roles(RolEnum.GERENTE_PROPIETARIO)),
    service: DependientesService = Depends(get_dependientes_service),
):
    ip = request.client.host if request.client else None
    return service.crear_dependiente(payload=payload, current_user=current_user, ip_origen=ip)


@router.get("", response_model=list[DependienteResponse])
def list_dependientes(
    current_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: DependientesService = Depends(get_dependientes_service),
):
    return service.list_dependientes(current_user=current_user)


@router.patch("/{dependiente_id}/estado", response_model=DependienteResponse)
def cambiar_estado_dependiente(
    dependiente_id: int,
    payload: DependienteEstadoUpdate,
    request: Request,
    current_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: DependientesService = Depends(get_dependientes_service),
):
    ip = request.client.host if request.client else None
    return service.cambiar_estado_dependiente(
        dependiente_id=dependiente_id,
        nuevo_estado=payload.estado,
        current_user=current_user,
        ip_origen=ip,
    )
