# SIDH — Servicios Backend de "Partes Diarias"

Backend REST modular desarrollado con **FastAPI**, **SQLAlchemy 2.0** y **Pydantic v2** para digitalizar el registro diario de ingreso, permanencia y salida de huéspedes (**Partes Diarias**) en establecimientos de hospedaje (hoteles, apart hoteles, hostales, residenciales y alojamientos).

---

## Contexto y Propósito

Tradicionalmente, los establecimientos de hospedaje presentan en papel sus **Partes Diarias** (pasajeros que llegaron, salieron y permanecen) ante la autoridad departamental de turismo. **SIDH** digitaliza este proceso proporcionando:

- **Registro formal de establecimientos y responsables**: los gerentes o propietarios solicitan acceso al sistema registrando sus datos personales y los de su establecimiento; un administrador verifica y habilita el alta.
- **Gestión delegada**: un gerente/propietario aprobado puede administrar sus establecimientos, configurar habitaciones/piezas y habilitar usuarios **dependientes** para operar la carga diaria.
- **Digitalización del formulario de Partes Diarias**: registro de ingresos, salidas y generación automática del resumen diario (`llegaron`, `salieron`, `permanecen`).
- **Trazabilidad y auditoría**: bitácora inmutable de eventos de seguridad y operaciones críticas.

---

## Cumplimiento Normativo y Seguridad

- **OWASP Top 10 / API Security 2025**:
  - Aislamiento estricto por establecimiento (**anti-BOLA / IDOR**).
  - Esquemas Pydantic estrictos con `extra="forbid"` (**anti-BOPLA**).
  - Hashing de contraseñas con **Argon2id**, JWT corto + Refresh Token con rotación y revocación (`jti`), bloqueo temporal ante fuerza bruta y *rate limiting*.
  - Cabeceras HTTP de endurecimiento (`HSTS`, `CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `X-Request-ID`).
  - Consultas 100% parametrizadas con SQLAlchemy 2.0 ORM.
- **ISO/IEC 27001**: control de acceso basado en roles (**RBAC**), gestión de secretos exclusivamente vía `.env`, enmascaramiento de PII en registros y tabla de auditoría inmutable (`auditoria_eventos`).
- **PISI (Bolivia)**: política de contraseñas seguras (mín. 10 caracteres, mayúscula, minúscula, dígito y símbolo), segregación de funciones y trazabilidad.
- **PIGE (Bolivia)**: API interoperable OpenAPI 3.1, UTF-8, zona horaria `America/La_Paz` (UTC-4) y respuestas JSON estandarizadas.
- **PISLEA (Bolivia)**: stack 100% software libre y estándares abiertos (Python, FastAPI, SQLAlchemy, PostgreSQL, Alembic, PyJWT, Argon2, Pytest, Ruff).

---

## Roles RBAC y Reglas de Negocio

| Rol | Capacidades principales |
| :--- | :--- |
| `ADMIN` | Revisar, aprobar o rechazar solicitudes de gerentes/establecimientos; consultar partes diarias y reportes globales; administrar catálogos. |
| `GERENTE_PROPIETARIO` | Solicitar registro inicial (y establecimientos adicionales); gestionar sus establecimientos y habitaciones; crear y habilitar/suspender dependientes; operar partes diarias de sus establecimientos. |
| `DEPENDIENTE` | Registrar ingresos, salidas y consultar partes diarias únicamente del establecimiento al que pertenece. |

### Reglas de Dominio Clave
- **Categorías**: el seeder inicial carga `5 estrellas`, `4 estrellas`, `3 estrellas`, `2 estrellas`, `1 estrella`, `A` y `B`. Las categorías **`A` y `B` solo pueden usarse en establecimientos de tipo `Alojamiento`** (y viceversa).
- **Procedencia**: campo opcional (`VARCHAR(100)`). Si la nacionalidad del huésped es **Bolivia (`BOL`)** y se registra procedencia, se valida contra el `ENUM` de los **9 departamentos de Bolivia** (`La Paz`, `Cochabamba`, `Santa Cruz`, `Oruro`, `Potosí`, `Chuquisaca`, `Tarija`, `Beni`, `Pando`). Para otras nacionalidades queda como campo de texto abierto opcional.
- **Nacionalidades**: se precargan las más comunes y cualquier usuario autenticado puede agregar nuevas mediante `POST /api/v1/catalogos/nacionalidades`.
- **Documento y Estado Civil**: `nro_ci_pasaporte` soporta hasta 20 caracteres (CI con complemento y pasaportes) y `estado_civil` utiliza nombres completos (`SOLTERO`, `CASADO`, `DIVORCIADO`, `VIUDO`, `CONCUBINO`).

---

## Estructura del Proyecto

```text
servicios-sidh/
├── .env.example              # Plantilla de configuración (sin credenciales)
├── .gitignore
├── pyproject.toml            # Dependencias, pytest y ruff
├── alembic.ini               # Configuración de migraciones
├── alembic/                  # Entorno y versiones de migraciones
├── app/
│   ├── main.py               # Fábrica create_app() de FastAPI
│   ├── core/                 # Config, BD, seguridad JWT, RBAC, enums, middlewares
│   ├── modules/
│   │   ├── auth/             # Login, refresh, logout, /me, cambio de contraseña
│   │   ├── solicitudes/      # Solicitud pública de acceso y aprobación por Admin
│   │   ├── catalogos/        # Categorías, tipos, nacionalidades, profesiones, departamentos
│   │   ├── establecimientos/ # Gerentes/Propietarios y Establecimientos
│   │   ├── habitaciones/     # Habitaciones y asignación por establecimiento
│   │   ├── dependientes/     # Gestión de dependientes por establecimiento
│   │   ├── partes_diarias/   # Ingresos, salidas y resumen diario
│   │   └── auditoria/        # Registro inmutable de eventos
│   └── seeds/                # Seeders idempotentes (categorías, catálogos, admin)
└── tests/
    ├── conftest.py           # Fixtures ligeras sin base de datos
    ├── fakes/                # Repositorios Fake en memoria (slots=True)
    └── unit/                 # Pruebas unitarias
```

---

## Desarrollo Local

### 1. Requisitos previos
- Python **3.12+**
- PostgreSQL **15+** (para ejecutar migraciones y la aplicación conectada a BD; no es necesario para ejecutar las pruebas unitarias)

### 2. Crear entorno virtual e instalar dependencias

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

### 3. Configurar variables de entorno
Copia la plantilla `.env.example` a `.env` y ajusta tus credenciales locales:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**
```bash
cp .env.example .env
```

Genera una clave segura para `JWT_SECRET_KEY` (mínimo 32 bytes):
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

### 4. Migraciones de base de datos (Alembic)
Con PostgreSQL en ejecución y la base `sidh_db` creada:
```bash
# Generar migración inicial (solo la primera vez o al cambiar modelos)
alembic revision --autogenerate -m "initial_schema"

# Aplicar migraciones pendientes
alembic upgrade head
```

### 5. Ejecutar seeders iniciales (idempotentes)
Carga categorías (`5 estrellas..1 estrella`, `A`, `B`), tipos de establecimiento, nacionalidades comunes, profesiones, tipos de habitación y el usuario `ADMIN` definido en `.env`:
```bash
python -m app.seeds.run_seeds
```

### 5.1 Restablecer la base de datos después de pruebas locales
Limpia todas las tablas (`TRUNCATE ... RESTART IDENTITY CASCADE`), vacía los respaldos locales, limpia la caché y vuelve a cargar todos los seeders (bloqueado automáticamente si `ENVIRONMENT="production"`):
```bash
# Restablecimiento completo + recarga automática de seeders
python -m app.seeds.reset_db --yes

# Alternativa: limpiar solo datos operativos (conservando catálogos y admin)
python -m app.seeds.reset_db --yes --only-operacionales
```

### 6. Levantar servidor de desarrollo
```bash
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
- Documentación interactiva (Swagger UI): `http://127.0.0.1:8000/docs`
- Redoc: `http://127.0.0.1:8000/redoc`
- Healthcheck: `http://127.0.0.1:8000/health`

### 7. Pruebas unitarias y análisis de calidad
Las pruebas unitarias usan **Fakes y Mocks ligeros en memoria** sin instanciar base de datos:
```bash
# Ejecutar suite completa de pruebas unitarias
pytest -v

# Linter y verificación de seguridad estática (Ruff)
ruff check app tests

# Formateo automático de código
ruff format app tests
```

---

## Despliegue en Producción

### 1. Variables de entorno obligatorias en producción
Configura `.env` (o secretos del orquestador/contenedor) asegurando:
```env
ENVIRONMENT="production"
DEBUG=false
DATABASE_URL="postgresql+psycopg://<usuario>:<password_segura>@<host>:5432/<db>?sslmode=require"
JWT_SECRET_KEY="<clave_aleatoria_>=48_caracteres>"
CORS_ORIGINS="https://tu-frontend-oficial.gob.bo"
FIRST_ADMIN_EMAIL="admin@tu-institucion.gob.bo"
FIRST_ADMIN_PASSWORD="<password_robusta_unica>"
```
> En `ENVIRONMENT="production"`, Swagger UI (`/docs`), Redoc (`/redoc`) y `/openapi.json` se deshabilitan automáticamente como medida de endurecimiento OWASP.

### 2. Instalación sin dependencias de desarrollo
```bash
python -m venv .venv
source .venv/bin/activate
pip install --no-cache-dir .
```

### 3. Migraciones y seeders antes de iniciar el servicio
```bash
alembic upgrade head
python -m app.seeds.run_seeds
```

### 4. Ejecutar servidor ASGI en producción
Se recomienda ejecutar detrás de un proxy reverso con TLS (Nginx / Caddy / Traefik) y múltiples workers:

**Con Uvicorn (multi-worker):**
```bash
uvicorn app.main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers 4 \
  --proxy-headers \
  --forwarded-allow-ips="*"
```

**Verificación de salud tras el despliegue:**
```bash
curl -fsS http://127.0.0.1:8000/health
```

---

## CI/CD con GitHub Actions y Docker

El workflow [ci-cd.yml](.github/workflows/ci-cd.yml) se ejecuta en cada `push` y `pull_request` hacia `main` y `develop`:

1. **`lint-and-security`**: verifica que `.env` no esté versionado en Git y ejecuta `ruff check` (incluyendo reglas de seguridad) y `ruff format --check`.
2. **`unit-tests`**: ejecuta toda la suite `pytest -v` usando Fakes y Mocks en memoria (sin BD).
3. **`migrations-and-seeds`**: levanta PostgreSQL 16 efímero, aplica `alembic upgrade head`, verifica sincronía con `alembic check`, ejecuta `run_seeds` dos veces (idempotencia) y prueba `reset_db --yes`.
4. **`build-and-publish` y `deploy-production`** *(solo en `push` a `main`, entorno `production`)*: construye la imagen con [Dockerfile](Dockerfile) (usuario no-root `sidh` + `HEALTHCHECK`), la publica en **GitHub Container Registry (GHCR)** y, si se configuran los secretos `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` y `DEPLOY_PATH` en el entorno `production` de GitHub, despliega automáticamente vía SSH.

---

## Resumen de Endpoints (`/api/v1`)

- **Sistema**: `GET /health`
- **Autenticación**: `POST /api/v1/auth/login`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`, `POST /api/v1/auth/change-password`
- **Solicitudes**: `POST /api/v1/solicitudes/registro`, `GET /api/v1/solicitudes`, `POST /api/v1/solicitudes/{id}/aprobar`, `POST /api/v1/solicitudes/{id}/rechazar`
- **Catálogos**: `GET /api/v1/catalogos/categorias`, `GET /api/v1/catalogos/tipos-establecimiento`, `GET /api/v1/catalogos/departamentos`, `GET /api/v1/catalogos/estados-civiles`, `GET/POST /api/v1/catalogos/nacionalidades`, `GET/POST /api/v1/catalogos/profesiones`, `GET/POST /api/v1/catalogos/tipos-habitaciones`
- **Establecimientos**: `GET /api/v1/establecimientos`, `GET /api/v1/establecimientos/{id}`, `PATCH /api/v1/establecimientos/{id}`, `POST /api/v1/establecimientos/solicitar-adicional`
- **Habitaciones**: `POST /api/v1/habitaciones/establecimiento/{id}`, `POST /api/v1/habitaciones/establecimiento/{id}/lote`, `GET /api/v1/habitaciones/establecimiento/{id}`, `PATCH/DELETE /api/v1/habitaciones/{habitacion_id}`
- **Dependientes**: `GET/POST /api/v1/dependientes`, `PATCH /api/v1/dependientes/{id}/estado`
- **Partes Diarias**: `POST /api/v1/partes-diarias` (Maestro-Detalle / `S/M`), borrador colaborativo (`/borrador/{id}`), `POST/GET /api/v1/partes-diarias/{id}/respaldo` (JPG/PNG/WEBP/PDF con SHA-256 + HMAC), `GET /api/v1/partes-diarias/{id}/verificar-respaldo`, `GET /api/v1/partes-diarias/resumen-diario`
- **Estadísticas Hoteleras**: `GET /api/v1/estadisticas-hoteleras/previsualizar/{establecimiento_id}`, `POST/GET /api/v1/estadisticas-hoteleras`, `POST/GET /api/v1/estadisticas-hoteleras/{id}/respaldo`, `GET /api/v1/estadisticas-hoteleras/{id}/verificar-respaldo`
