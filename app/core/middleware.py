"""Middlewares de seguridad OWASP 2025, trazabilidad (Request-ID) y Rate Limiting."""

import time
from collections import deque
from uuid import uuid4

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.core.config import get_settings


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Agrega cabeceras HTTP de endurecimiento OWASP 2025 / PISI."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or str(uuid4())
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        response.headers["Cache-Control"] = "no-store"
        response.headers["Pragma"] = "no-cache"
        response.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
        if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
            response.headers["Content-Security-Policy"] = (
                "default-src 'none'; frame-ancestors 'none'"
            )
        return response


class InMemoryRateLimitMiddleware(BaseHTTPMiddleware):
    """Rate limiter ligero por ventana deslizante de 60s con cota de memoria."""

    _MAX_TRACKED_KEYS = 2048

    def __init__(self, app):
        super().__init__(app)
        self._hits: dict[str, deque[float]] = {}

    def _resolve_limit(self, path: str) -> int:
        settings = get_settings()
        if "/auth/login" in path or "/auth/refresh" in path:
            return settings.RATE_LIMIT_AUTH
        if "/solicitudes/registro" in path:
            return settings.RATE_LIMIT_PUBLIC_REQUEST
        return settings.RATE_LIMIT_DEFAULT

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        settings = get_settings()
        if not settings.RATE_LIMIT_ENABLED:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        bucket_key = f"{client_ip}:{request.url.path}"
        limit = self._resolve_limit(request.url.path)
        now = time.monotonic()
        window_start = now - 60.0

        if len(self._hits) > self._MAX_TRACKED_KEYS:
            self._hits.clear()

        timestamps = self._hits.setdefault(bucket_key, deque())
        while timestamps and timestamps[0] < window_start:
            timestamps.popleft()

        if len(timestamps) >= limit:
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "error": "RATE_LIMIT_EXCEEDED",
                    "detail": "Demasiadas solicitudes. Intente nuevamente en un minuto.",
                    "request_id": getattr(request.state, "request_id", None),
                },
            )

        timestamps.append(now)
        return await call_next(request)
