"""Endpoints FastAPI para catálogos y enumeraciones de referencia."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import DepartamentoBoliviaEnum, EstadoCivilEnum, RolEnum
from app.core.rbac import CurrentUser, require_roles
from app.modules.catalogos.repository import (
    CatalogosRepositoryProtocol,
    SqlAlchemyCatalogosRepository,
)
from app.modules.catalogos.schemas import (
    CategoriaResponse,
    NacionalidadCreate,
    NacionalidadResponse,
    ProfesionCreate,
    ProfesionResponse,
    TipoEstablecimientoResponse,
    TipoHabitacionCreate,
    TipoHabitacionResponse,
)
from app.modules.catalogos.service import CatalogosService

router = APIRouter(prefix="/catalogos", tags=["Catálogos"])


def get_catalogos_repository(db: Session = Depends(get_db)) -> CatalogosRepositoryProtocol:
    return SqlAlchemyCatalogosRepository(db)


def get_catalogos_service(
    repo: CatalogosRepositoryProtocol = Depends(get_catalogos_repository),
) -> CatalogosService:
    return CatalogosService(repo=repo)


@router.get("/categorias", response_model=list[CategoriaResponse])
def list_categorias(service: CatalogosService = Depends(get_catalogos_service)):
    return service.list_categorias()


@router.get("/tipos-establecimiento", response_model=list[TipoEstablecimientoResponse])
def list_tipos_establecimiento(service: CatalogosService = Depends(get_catalogos_service)):
    return service.list_tipos_establecimiento()


@router.get("/departamentos", response_model=list[str], summary="Los 9 departamentos de Bolivia")
def list_departamentos() -> list[str]:
    return [d.value for d in DepartamentoBoliviaEnum]


@router.get("/estados-civiles", response_model=list[str], summary="Estados civiles permitidos")
def list_estados_civiles() -> list[str]:
    return [e.value for e in EstadoCivilEnum]


@router.get("/nacionalidades", response_model=list[NacionalidadResponse])
def list_nacionalidades(service: CatalogosService = Depends(get_catalogos_service)):
    return service.list_nacionalidades()


@router.post(
    "/nacionalidades",
    response_model=NacionalidadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Agregar nueva nacionalidad al catálogo",
)
def create_nacionalidad(
    payload: NacionalidadCreate,
    _user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: CatalogosService = Depends(get_catalogos_service),
):
    return service.create_nacionalidad(
        nacionalidad=payload.nacionalidad,
        codificacion=payload.codificacion,
    )


@router.get("/profesiones", response_model=list[ProfesionResponse])
def list_profesiones(service: CatalogosService = Depends(get_catalogos_service)):
    return service.list_profesiones()


@router.post(
    "/profesiones",
    response_model=ProfesionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Agregar nueva profesión al catálogo",
)
def create_profesion(
    payload: ProfesionCreate,
    _user: CurrentUser = Depends(
        require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO, RolEnum.DEPENDIENTE)
    ),
    service: CatalogosService = Depends(get_catalogos_service),
):
    return service.create_profesion(profesion=payload.profesion)


@router.get("/tipos-habitaciones", response_model=list[TipoHabitacionResponse])
def list_tipos_habitaciones(service: CatalogosService = Depends(get_catalogos_service)):
    return service.list_tipos_habitacion()


@router.post(
    "/tipos-habitaciones",
    response_model=TipoHabitacionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear nuevo tipo de habitación",
)
def create_tipo_habitacion(
    payload: TipoHabitacionCreate,
    _user: CurrentUser = Depends(require_roles(RolEnum.ADMIN, RolEnum.GERENTE_PROPIETARIO)),
    service: CatalogosService = Depends(get_catalogos_service),
):
    return service.create_tipo_habitacion(
        tipo_habitacion=payload.tipo_habitacion,
        descripcion=payload.descripcion,
    )
