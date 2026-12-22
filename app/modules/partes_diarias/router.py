"""Endpoints FastAPI Maestro-Detalle para Partes Diarias, S/M y Respaldo."""

from datetime import date

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.cache import CacheProtocol, get_draft_cache
from app.core.database import get_db
from app.core.enums import EstadoParteDiariaEnum, RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.core.storage import FileStorageProtocol, LocalFileStorage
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
    BorradorCabeceraUpdate,
    BorradorEnviarRequest,
    BorradorEstadoResponse,
    EstadoHabitacionesEstablecimientoResponse,
    ParteDiariaCreate,
    ParteDiariaDetalleCreate,
    ParteDiariaResponse,
    PrevisualizarMovimientosRequest,
    PrevisualizarMovimientosResponse,
    ResumenDiarioResponse,
    VerificacionRespaldoResponse,
)
from app.modules.partes_diarias.service import PartesDiariasService

router = APIRouter(prefix="/partes-diarias", tags=["Partes Diarias"])


def get_partes_diarias_repository(
    db: Session = Depends(get_db),
) -> PartesDiariasRepositoryProtocol:
    return SqlAlchemyPartesDiariasRepository(db)


def get_file_storage() -> FileStorageProtocol:
    return LocalFileStorage()


def get_partes_diarias_service(
    partes_repo: PartesDiariasRepositoryProtocol = Depends(get_partes_diarias_repository),
    hab_repo: HabitacionesRepositoryProtocol = Depends(get_habitaciones_repository),
    est_repo: EstablecimientosRepositoryProtocol = Depends(get_establecimientos_repository),
    dep_repo: DependientesRepositoryProtocol = Depends(get_dependientes_repository),
    cat_repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
    storage: FileStorageProtocol = Depends(get_file_storage),
    cache: CacheProtocol = Depends(get_draft_cache),
) -> PartesDiariasService:
    return PartesDiariasService(
        partes_repo=partes_repo,
        hab_repo=hab_repo,
        est_repo=est_repo,
        dep_repo=dep_repo,
        cat_repo=cat_repo,
        audit_repo=audit_repo,
        storage=storage,
        cache=cache,
    )


@router.post(
    "",
    response_model=ParteDiariaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cargar Parte Diaria completa (detalles en lote o Sin Movimiento S/M)",
)
def registrar_parte_diaria(
    payload: ParteDiariaCreate,
    request: Request,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.registrar_parte_diaria(payload=payload, current_user=current_user, ip_origen=ip)


@router.post(
    "/{parte_id}/respaldo",
    response_model=ParteDiariaResponse,
    summary="Adjuntar respaldo único e inmutable (JPG, PNG, WEBP, PDF) con validación SHA-256/HMAC",
)
async def cargar_respaldo(
    parte_id: int,
    request: Request,
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    content = await file.read()
    ip = request.client.host if request.client else None
    return service.cargar_respaldo(
        parte_id=parte_id,
        content=content,
        filename=file.filename,
        current_user=current_user,
        ip_origen=ip,
    )


@router.get(
    "/{parte_id}/respaldo",
    summary="Descargar o previsualizar el archivo físico de respaldo (imagen o PDF)",
)
def obtener_respaldo(
    parte_id: int,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
) -> Response:
    content, mime_type, filename, sha256 = service.obtener_respaldo_archivo(
        parte_id=parte_id,
        current_user=current_user,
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
    "/{parte_id}/verificar-respaldo",
    response_model=VerificacionRespaldoResponse,
    summary="Verificar integridad criptográfica (SHA-256 + HMAC + metadatos) del respaldo",
)
def verificar_respaldo(
    parte_id: int,
    current_user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.verificar_respaldo(parte_id=parte_id, current_user=current_user)


@router.get(
    "/borrador/{establecimiento_id}",
    response_model=BorradorEstadoResponse,
    summary="Obtener borrador colaborativo activo (con caché TTL y plazo 11:59 AM)",
)
def obtener_borrador(
    establecimiento_id: int,
    fecha: date | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.obtener_borrador(
        establecimiento_id=establecimiento_id,
        current_user=current_user,
        fecha=fecha,
    )


@router.post(
    "/borrador/{establecimiento_id}/movimientos",
    response_model=ParteDiariaResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Agregar un movimiento al borrador colaborativo sin pisar otros turnos",
)
def agregar_movimiento_borrador(
    establecimiento_id: int,
    payload: ParteDiariaDetalleCreate,
    request: Request,
    fecha: date | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.agregar_movimiento_borrador(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
        fecha=fecha,
        ip_origen=ip,
    )


@router.delete(
    "/borrador/{establecimiento_id}/movimientos/{detalle_id}",
    response_model=ParteDiariaResponse,
    summary="Eliminar un movimiento específico del borrador colaborativo",
)
def eliminar_movimiento_borrador(
    establecimiento_id: int,
    detalle_id: int,
    request: Request,
    fecha: date | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.eliminar_movimiento_borrador(
        establecimiento_id=establecimiento_id,
        detalle_id=detalle_id,
        current_user=current_user,
        fecha=fecha,
        ip_origen=ip,
    )


@router.patch(
    "/borrador/{establecimiento_id}",
    response_model=ParteDiariaResponse,
    summary="Actualizar S/M u observaciones en borrador (con concurrencia optimista)",
)
def actualizar_cabecera_borrador(
    establecimiento_id: int,
    payload: BorradorCabeceraUpdate,
    request: Request,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.actualizar_cabecera_borrador(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
        ip_origen=ip,
    )


@router.post(
    "/borrador/{establecimiento_id}/enviar",
    response_model=ParteDiariaResponse,
    summary="Enviar y sellar definitivamente el borrador antes de las 12:00 PM del día siguiente",
)
def enviar_borrador(
    establecimiento_id: int,
    payload: BorradorEnviarRequest,
    request: Request,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.DEPENDIENTE, RolEnum.GERENTE_PROPIETARIO)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    ip = request.client.host if request.client else None
    return service.enviar_borrador(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
        ip_origen=ip,
    )


@router.get(
    "",
    response_model=list[ParteDiariaResponse],
    summary="Listar Partes Diarias con sus detalles (aislamiento por rol)",
)
def list_partes_diarias(
    establecimiento_id: int | None = None,
    fecha: date | None = None,
    sin_movimiento: bool | None = None,
    estado: EstadoParteDiariaEnum | None = None,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.list_partes(
        current_user=current_user,
        establecimiento_id=establecimiento_id,
        fecha=fecha,
        sin_movimiento=sin_movimiento,
        estado=estado,
    )


@router.get(
    "/estado-habitaciones/{establecimiento_id}",
    response_model=EstadoHabitacionesEstablecimientoResponse,
    summary="Ver habitaciones OCUPADAS (con sus huéspedes actuales) y LIBRES del establecimiento",
)
def estado_habitaciones(
    establecimiento_id: int,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.estado_habitaciones(
        establecimiento_id=establecimiento_id,
        current_user=current_user,
    )


@router.post(
    "/previsualizar-movimientos/{establecimiento_id}",
    response_model=PrevisualizarMovimientosResponse,
    summary="Previsualizar habitaciones con permanencia y libres al registrar salidas",
)
def previsualizar_movimientos(
    establecimiento_id: int,
    payload: PrevisualizarMovimientosRequest,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE, RolEnum.ADMIN)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.previsualizar_movimientos(
        establecimiento_id=establecimiento_id,
        payload=payload,
        current_user=current_user,
    )


@router.get(
    "/resumen-diario",
    response_model=ResumenDiarioResponse,
    summary="Resumen diario del formulario físico (Llegaron, Salieron, Permanecen o S/M)",
)
def resumen_diario(
    fecha: date,
    establecimiento_id: int,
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


@router.get(
    "/{parte_id}",
    response_model=ParteDiariaResponse,
    summary="Obtener detalle completo de una Parte Diaria",
)
def get_parte_diaria(
    parte_id: int,
    current_user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: PartesDiariasService = Depends(get_partes_diarias_service),
):
    return service.get_parte_diaria(parte_id=parte_id, current_user=current_user)
