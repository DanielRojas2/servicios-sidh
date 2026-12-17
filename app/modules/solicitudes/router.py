"""Endpoints FastAPI para solicitudes de acceso y aprobación por Administrador."""

from fastapi import APIRouter, Depends, Request, status

from app.core.enums import EstadoEstablecimientoEnum, RolEnum
from app.core.rbac import CurrentUser, get_auth_repository, require_roles
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.repository import AuthRepositoryProtocol
from app.modules.auth.router import get_auditoria_repository
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.router import get_establecimientos_repository
from app.modules.establecimientos.schemas import EstablecimientoResponse
from app.modules.solicitudes.schemas import (
    RevisionSolicitudRequest,
    SolicitudAccesoRequest,
    SolicitudAccesoResponse,
)
from app.modules.solicitudes.service import SolicitudesService

router = APIRouter(prefix="/solicitudes", tags=["Solicitudes de Acceso"])


def get_solicitudes_service(
    auth_repo: AuthRepositoryProtocol = Depends(get_auth_repository),
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    cat_repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
) -> SolicitudesService:
    return SolicitudesService(
        auth_repo=auth_repo,
        est_repo=est_repo,
        cat_repo=cat_repo,
        audit_repo=audit_repo,
    )


@router.post(
    "/registro",
    response_model=SolicitudAccesoResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Solicitar acceso al sistema (Gerente/Propietario + Establecimiento)",
)
def registrar_solicitud(
    payload: SolicitudAccesoRequest,
    request: Request,
    service: SolicitudesService = Depends(get_solicitudes_service),
) -> SolicitudAccesoResponse:
    ip = request.client.host if request.client else None
    return service.registrar_solicitud(payload=payload, ip_origen=ip)


@router.get(
    "",
    response_model=list[EstablecimientoResponse],
    summary="Listar solicitudes de establecimientos (Solo ADMIN)",
)
def listar_solicitudes(
    estado: EstadoEstablecimientoEnum | None = EstadoEstablecimientoEnum.PENDIENTE,
    _admin: CurrentUser = Depends(require_roles(RolEnum.ADMIN)),
    service: SolicitudesService = Depends(get_solicitudes_service),
):
    return service.listar_solicitudes(estado=estado)


@router.post(
    "/{establecimiento_id}/aprobar",
    response_model=EstablecimientoResponse,
    summary="Habilitar y dar de alta solicitud de Gerente y Establecimiento (Solo ADMIN)",
)
def aprobar_solicitud(
    establecimiento_id: int,
    payload: RevisionSolicitudRequest,
    request: Request,
    admin_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN)),
    service: SolicitudesService = Depends(get_solicitudes_service),
):
    ip = request.client.host if request.client else None
    return service.aprobar_solicitud(
        establecimiento_id=establecimiento_id,
        admin_user=admin_user,
        observacion=payload.observacion,
        ip_origen=ip,
    )


@router.post(
    "/{establecimiento_id}/rechazar",
    response_model=EstablecimientoResponse,
    summary="Rechazar solicitud de registro (Solo ADMIN)",
)
def rechazar_solicitud(
    establecimiento_id: int,
    payload: RevisionSolicitudRequest,
    request: Request,
    admin_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN)),
    service: SolicitudesService = Depends(get_solicitudes_service),
):
    ip = request.client.host if request.client else None
    return service.rechazar_solicitud(
        establecimiento_id=establecimiento_id,
        admin_user=admin_user,
        observacion=payload.observacion,
        ip_origen=ip,
    )
