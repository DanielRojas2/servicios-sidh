"""Endpoints FastAPI para Estadísticas Hoteleras mensuales."""

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.core.storage import FileStorageProtocol
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.router import get_auditoria_repository
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.dependientes.router import get_dependientes_repository
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.establecimientos.router import get_establecimientos_repository
from app.modules.estadisticas_hoteleras.repository import (
    EstadisticasRepositoryProtocol,
    SqlAlchemyEstadisticasRepository,
)
from app.modules.estadisticas_hoteleras.schemas import (
    EstadisticaHoteleraCreate,
    EstadisticaHoteleraResponse,
    PrevisualizacionEstadisticaResponse,
    VerificacionRespaldoEstadisticaResponse,
)
from app.modules.estadisticas_hoteleras.service import EstadisticasHotelerasService
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.habitaciones.router import get_habitaciones_repository
from app.modules.partes_diarias.repository import PartesDiariasRepositoryProtocol
from app.modules.partes_diarias.router import get_file_storage, get_partes_diarias_repository

router = APIRouter(prefix="/estadisticas-hoteleras", tags=["Estadísticas Hoteleras"])


def get_estadisticas_repository(
    db: Session = Depends(get_db),
) -> EstadisticasRepositoryProtocol:
    return SqlAlchemyEstadisticasRepository(db)


def get_estadisticas_service(
    stats_repo: EstadisticasRepositoryProtocol = Depends(get_estadisticas_repository),
    partes_repo: PartesDiariasRepositoryProtocol = Depends(get_partes_diarias_repository),
    hab_repo: HabitacionesRepositoryProtocol = Depends(get_habitaciones_repository),
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    dep_repo: DependientesRepositoryProtocol = Depends(get_dependientes_repository),
    cat_repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
    storage: FileStorageProtocol = Depends(get_file_storage),
) -> EstadisticasHotelerasService:
    return EstadisticasHotelerasService(
        stats_repo=stats_repo,
        partes_repo=partes_repo,
        hab_repo=hab_repo,
        est_repo=est_repo,
        dep_repo=dep_repo,
        cat_repo=cat_repo,
        audit_repo=audit_repo,
        storage=storage,
    )


@router.get(
    "/previsualizar/{establecimiento_id}",
    response_model=PrevisualizacionEstadisticaResponse,
    summary="Previsualizar automáticamente la Estadística Hotelera del mes desde Partes Diarias",
)
def previsualizar_estadistica(
    establecimiento_id: int,
    anio: int = Query(ge=2020, le=2100),
    mes: int = Query(ge=1, le=12),
    ciudad: str = Query(default="Oruro", min_length=2, max_length=80),
    empleados_permanentes: int = Query(default=0, ge=0, le=5000),
    empleados_eventuales: int = Query(default=0, ge=0, le=5000),
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
):
    return service.previsualizar(
        establecimiento_id=establecimiento_id,
        anio=anio,
        mes=mes,
        current_user=current_user,
        ciudad=ciudad,
        empleados_permanentes=empleados_permanentes,
        empleados_eventuales=empleados_eventuales,
    )


@router.post(
    "",
    response_model=EstadisticaHoteleraResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Generar Estadística Hotelera mensual (plazo límite: día 5 a las 23:59:59)",
)
def generar_estadistica(
    payload: EstadisticaHoteleraCreate,
    request: Request,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
):
    ip = request.client.host if request.client else None
    return service.generar_estadistica(payload=payload, current_user=current_user, ip_origen=ip)


@router.post(
    "/{estadistica_id}/respaldo",
    response_model=EstadisticaHoteleraResponse,
    summary="Adjuntar respaldo único e inmutable (JPG, PNG, WEBP, PDF) con SHA-256/HMAC",
)
async def cargar_respaldo_estadistica(
    estadistica_id: int,
    request: Request,
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
):
    content = await file.read()
    ip = request.client.host if request.client else None
    return service.cargar_respaldo(
        estadistica_id=estadistica_id,
        content=content,
        filename=file.filename,
        current_user=current_user,
        ip_origen=ip,
    )


@router.get(
    "/{estadistica_id}/respaldo",
    summary="Visualizar o descargar el respaldo físico adjunto (Admin y establecimiento dueño)",
)
def obtener_respaldo_estadistica(
    estadistica_id: int,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
) -> Response:
    content, mime_type, filename, sha256 = service.obtener_respaldo_archivo(
        estadistica_id=estadistica_id, current_user=current_user
    )
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{filename}"',
            "X-Respaldo-SHA256": sha256,
        },
    )


@router.get(
    "/{estadistica_id}/verificar-respaldo",
    response_model=VerificacionRespaldoEstadisticaResponse,
    summary="Verificar integridad criptográfica (SHA-256 + HMAC) del respaldo mensual",
)
def verificar_respaldo_estadistica(
    estadistica_id: int,
    current_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
):
    return service.verificar_respaldo(estadistica_id=estadistica_id, current_user=current_user)


@router.get(
    "",
    response_model=list[EstadisticaHoteleraResponse],
    summary="Listar Estadísticas Hoteleras generadas (aislamiento por rol)",
)
def list_estadisticas(
    establecimiento_id: int | None = None,
    anio: int | None = Query(default=None, ge=2020, le=2100),
    mes: int | None = Query(default=None, ge=1, le=12),
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
):
    return service.list_estadisticas(
        current_user=current_user,
        establecimiento_id=establecimiento_id,
        anio=anio,
        mes=mes,
    )


@router.get(
    "/{estadistica_id}",
    response_model=EstadisticaHoteleraResponse,
    summary="Consultar una Estadística Hotelera completa",
)
def get_estadistica(
    estadistica_id: int,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: EstadisticasHotelerasService = Depends(get_estadisticas_service),
):
    return service.get_estadistica(estadistica_id=estadistica_id, current_user=current_user)
