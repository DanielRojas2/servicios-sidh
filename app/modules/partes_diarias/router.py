"""Endpoints FastAPI para Partes Diarias y Resumen Diario."""

from datetime import date

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.router import get_auditoria_repository
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.dependientes.router import get_dependientes_repository
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.router import get_establecimientos_repository
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.habitaciones.router import get_habitaciones_repository
from app.modules.partes_diarias.repository import (
    PartesDiariasRepositoryProtocol,
    SqlAlchemyPartesDiariasRepository,
)
from app.modules.partes_diarias.schemas import (
    ParteDiariaCreate,
    ParteDiariaResponse,
    ParteDiariaSalidaRequest,
    ResumenDiarioResponse,
)
from app.modules.partes_diarias.service import PartesDiariasService

router = APIRouter(prefix="/partes-diarias", tags=["Partes Diarias"])


def get_partes_diarias_repository(
    db: Session = Depends(get_db),
) -> PartesDiariasRepositoryProtocol:
    return SqlAlchemyPartesDiariasRepository(db)


def get_partes_diarias_service(
    partes_repo: PartesDiariasRepositoryProtocol = Depends(get_partes_diarias_repository),
    hab_repo: HabitacionesRepositoryProtocol = Depends(get_habitaciones_repository),
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    dep_repo: DependientesRepositoryProtocol = Depends(get_dependientes_repository),
    cat_repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
) -> PartesDiariasService:
    return PartesDiariasService(
        partes_repo=partes_repo,
        hab_repo=hab_repo,
        est_repo=est_repo,
        dep_repo=dep_repo,
        cat_repo=cat_repo,
        audit_repo=audit_repo,
    )


@router.post(
    "",
    response_model=ParteDiariaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar ingreso de huésped en Parte Diaria",
)
def registrar_ingreso(
    payload: ParteDiariaCreate,
    request: Request,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.registrar_ingreso(payload=payload, current_user=current_user, ip_origen=ip)


@router.patch(
    "/{parte_id}/salida",
    response_model=ParteDiariaResponse,
    summary="Registrar salida de huésped",
)
def registrar_salida(
    parte_id: int,
    payload: ParteDiariaSalidaRequest,
    request: Request,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.registrar_salida(
        parte_id=parte_id, payload=payload, current_user=current_user, ip_origen=ip
    )


@router.get(
    "",
    response_model=list[ParteDiariaResponse],
    summary="Consultar registros de Partes Diarias (con aislamiento por rol)",
)
def list_partes_diarias(
    establecimiento_id: int | None = None,
    fecha_ingreso: date | None = None,
    id_nacionalidad: int | None = None,
    procedencia: str | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.list_partes(
        current_user=current_user,
        establecimiento_id=establecimiento_id,
        fecha_ingreso=fecha_ingreso,
        id_nacionalidad=id_nacionalidad,
        procedencia=procedencia,
    )


@router.get(
    "/resumen-diario",
    response_model=ResumenDiarioResponse,
    summary="Reporte diario (Llegaron, Salieron, Permanecen)",
)
def resumen_diario(
    fecha: date,
    establecimiento_id: int | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.resumen_diario(
        current_user=current_user,
        fecha=fecha,
        establecimiento_id=establecimiento_id,
    )
