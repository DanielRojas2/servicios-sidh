"""Fixtures ligeras para pruebas unitarias sin base de datos (Fakes y Mocks)."""

from collections.abc import Generator
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from app.core.cache import InMemoryTTLCache, get_draft_cache
from app.core.config import get_settings
from app.core.enums import EstadoUsuarioEnum, RolEnum
from app.core.rbac import get_auth_repository
from app.core.security import hash_password
from app.main import create_app
from app.modules.auth.router import get_auditoria_repository
from app.modules.catalogos.router import get_catalogos_repository
from app.modules.dependientes.router import get_dependientes_repository
from app.modules.establecimientos.router import get_establecimientos_repository
from app.modules.estadisticas_hoteleras.router import get_estadisticas_repository
from app.modules.habitaciones.router import get_habitaciones_repository
from app.modules.partes_diarias.router import (
    get_file_storage,
    get_partes_diarias_repository,
)
from tests.fakes.repositories import (
    FakeAuditoriaRepository,
    FakeAuthRepository,
    FakeCatalogosRepository,
    FakeDependientesRepository,
    FakeEstablecimientosRepository,
    FakeEstadisticasRepository,
    FakeFileStorage,
    FakeHabitacionesRepository,
    FakePartesDiariasRepository,
)

# Hash precalculado una sola vez por sesión de pruebas para evitar consumo repetido de CPU/RAM
ADMIN_PASSWORD = "AdminSidh#2026!Secure"
_ADMIN_PASSWORD_HASH = hash_password(ADMIN_PASSWORD)


@dataclass(slots=True)
class FakeContainer:
    auth: FakeAuthRepository
    audit: FakeAuditoriaRepository
    catalogos: FakeCatalogosRepository
    establecimientos: FakeEstablecimientosRepository
    habitaciones: FakeHabitacionesRepository
    dependientes: FakeDependientesRepository
    partes: FakePartesDiariasRepository
    estadisticas: FakeEstadisticasRepository
    storage: FakeFileStorage
    cache: InMemoryTTLCache


@pytest.fixture
def fakes() -> FakeContainer:
    cat = FakeCatalogosRepository()
    container = FakeContainer(
        auth=FakeAuthRepository(),
        audit=FakeAuditoriaRepository(),
        catalogos=cat,
        establecimientos=FakeEstablecimientosRepository(),
        habitaciones=FakeHabitacionesRepository(cat),
        dependientes=FakeDependientesRepository(),
        partes=FakePartesDiariasRepository(),
        estadisticas=FakeEstadisticasRepository(),
        storage=FakeFileStorage(),
        cache=InMemoryTTLCache(max_entries=64),
    )
    container.auth.create_usuario(
        correo="admin@sidh.gob.bo",
        password_hash=_ADMIN_PASSWORD_HASH,
        rol=RolEnum.ADMIN,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    return container


@pytest.fixture
def client(
    fakes: FakeContainer, monkeypatch: pytest.MonkeyPatch
) -> Generator[TestClient, None, None]:
    settings = get_settings()
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", False)

    app = create_app()
    app.dependency_overrides[get_auth_repository] = lambda: fakes.auth
    app.dependency_overrides[get_auditoria_repository] = lambda: fakes.audit
    app.dependency_overrides[get_catalogos_repository] = lambda: fakes.catalogos
    app.dependency_overrides[get_establecimientos_repository] = lambda: fakes.establecimientos
    app.dependency_overrides[get_habitaciones_repository] = lambda: fakes.habitaciones
    app.dependency_overrides[get_dependientes_repository] = lambda: fakes.dependientes
    app.dependency_overrides[get_partes_diarias_repository] = lambda: fakes.partes
    app.dependency_overrides[get_estadisticas_repository] = lambda: fakes.estadisticas
    app.dependency_overrides[get_file_storage] = lambda: fakes.storage
    app.dependency_overrides[get_draft_cache] = lambda: fakes.cache

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
