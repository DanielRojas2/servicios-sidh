# Imagen oficial slim Python 3.12 (PISLEA / OWASP Container Security)
FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Usuario no-root para ejecución segura (ISO 27001 / OWASP)
RUN addgroup --system sidh && adduser --system --ingroup sidh sidh

COPY pyproject.toml alembic.ini ./
COPY alembic ./alembic
COPY app ./app

RUN python -m pip install --upgrade pip \
    && pip install --no-cache-dir . \
    && mkdir -p /app/uploads/respaldos \
    && chown -R sidh:sidh /app

USER sidh

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4", "--proxy-headers", "--forwarded-allow-ips", "*"]
