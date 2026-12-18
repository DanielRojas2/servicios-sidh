"""Configuración centralizada mediante pydantic-settings (.env)."""

from functools import lru_cache
from zoneinfo import ZoneInfo

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Parámetros de configuración cargados desde variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "SIDH - Servicios de Partes Diarias"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    TIMEZONE: str = "America/La_Paz"

    # PostgreSQL (PISLEA)
    DATABASE_URL: str = "postgresql+psycopg://sidh_user:sidh_dev_pass@localhost:5432/sidh_db"
    DB_ECHO: bool = False
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20

    # JWT (ISO 27001 A.8.24 / OWASP 2025)
    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Políticas anti-fuerza bruta (PISI / OWASP 2025)
    MAX_LOGIN_ATTEMPTS: int = 5
    LOCKOUT_MINUTES: int = 15
    RATE_LIMIT_DEFAULT: int = 100
    RATE_LIMIT_AUTH: int = 10
    RATE_LIMIT_PUBLIC_REQUEST: int = 5
    RATE_LIMIT_ENABLED: bool = True

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    # Seeder de administrador inicial (obligatorio definir en .env)
    FIRST_ADMIN_EMAIL: str = "admin@sidh.gob.bo"
    FIRST_ADMIN_PASSWORD: str = ""

    # Almacenamiento e integridad de respaldos (OWASP / ISO 27001 / PISI)
    RESPALDOS_DIR: str = "uploads/respaldos"
    MAX_RESPALDO_SIZE_MB: int = 10
    FILE_INTEGRITY_SECRET: str = ""

    @property
    def max_respaldo_bytes(self) -> int:
        return self.MAX_RESPALDO_SIZE_MB * 1024 * 1024

    @property
    def effective_integrity_secret(self) -> str:
        return self.FILE_INTEGRITY_SECRET or self.JWT_SECRET_KEY

    @field_validator(
        "RATE_LIMIT_DEFAULT",
        "RATE_LIMIT_AUTH",
        "RATE_LIMIT_PUBLIC_REQUEST",
        mode="before",
    )
    @classmethod
    def parse_rate_limit(cls, value: int | str) -> int:
        """Acepta formato entero o 'N/minute' desde .env."""
        if isinstance(value, int):
            return value
        raw = str(value).strip()
        if "/" in raw:
            raw = raw.split("/", maxsplit=1)[0]
        return int(raw)

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.TIMEZONE)

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT.lower() == "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Devuelve la instancia cacheada de configuración."""
    return Settings()
