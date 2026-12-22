"""Fábrica de la aplicación FastAPI para SIDH - Servicios de Partes Diarias."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.middleware import InMemoryRateLimitMiddleware, SecurityHeadersMiddleware
from app.modules.auth.router import router as auth_router
from app.modules.catalogos.router import router as catalogos_router
from app.modules.dependientes.router import router as dependientes_router
from app.modules.establecimientos.router import router as establecimientos_router
from app.modules.estadisticas_hoteleras.router import router as estadisticas_router
from app.modules.habitaciones.router import router as habitaciones_router
from app.modules.partes_diarias.router import router as partes_diarias_router
from app.modules.solicitudes.router import router as solicitudes_router


def create_app() -> FastAPI:
    settings = get_settings()
    docs_url = None if settings.is_production else "/docs"
    redoc_url = None if settings.is_production else "/redoc"
    openapi_url = None if settings.is_production else "/openapi.json"

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "API REST modular para la digitalización de Partes Diarias (SIDH). "
            "Cumplimiento OWASP 2025, ISO/IEC 27001, PISI, PIGE y PISLEA."
        ),
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )
    app.add_middleware(InMemoryRateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)

    register_exception_handlers(app)

    prefix = settings.API_V1_PREFIX
    app.include_router(auth_router, prefix=prefix)
    app.include_router(solicitudes_router, prefix=prefix)
    app.include_router(catalogos_router, prefix=prefix)
    app.include_router(establecimientos_router, prefix=prefix)
    app.include_router(habitaciones_router, prefix=prefix)
    app.include_router(dependientes_router, prefix=prefix)
    app.include_router(partes_diarias_router, prefix=prefix)
    app.include_router(estadisticas_router, prefix=prefix)

    @app.get("/health", tags=["Sistema"], summary="Estado de salud del servicio")
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": settings.APP_NAME, "version": settings.APP_VERSION}

    return app


app = create_app()
