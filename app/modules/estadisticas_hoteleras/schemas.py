"""Esquemas Pydantic v2 para Estadísticas Hoteleras mensuales."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EstadisticaHoteleraCreate(BaseModel):
    """Datos mínimos que confirma el usuario; el resto se calcula desde Partes Diarias."""

    model_config = ConfigDict(extra="forbid")

    id_establecimiento: int = Field(gt=0)
    anio: int = Field(ge=2020, le=2100)
    mes: int = Field(ge=1, le=12)
    ciudad: str = Field(default="Oruro", min_length=2, max_length=80)
    empleados_permanentes: int = Field(default=0, ge=0, le=5000)
    empleados_eventuales: int = Field(default=0, ge=0, le=5000)
    observaciones: str | None = Field(default=None, max_length=500)

    @field_validator("ciudad")
    @classmethod
    def clean_ciudad(cls, value: str) -> str:
        return value.strip()

    @field_validator("observaciones")
    @classmethod
    def clean_obs(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class ResumenGrupoEstadistica(BaseModel):
    ingresos: int
    permanencias: int
    total: int


class ResumenEstadisticaMensual(BaseModel):
    nacionales: ResumenGrupoEstadistica
    extranjeros: ResumenGrupoEstadistica
    total: ResumenGrupoEstadistica


class PrevisualizacionEstadisticaResponse(BaseModel):
    """Previsualización automática del formulario antes de confirmar su generación."""

    id_establecimiento: int
    anio: int
    mes: int
    plazo_limite_entrega: datetime
    en_plazo: bool
    segundos_restantes: int
    ya_generada: bool
    dias_con_parte_enviada: int
    datos_calculados: dict[str, Any]


class EstadisticaHoteleraResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_establecimiento: int
    anio: int
    mes: int
    ciudad: str
    empleados_permanentes: int
    empleados_eventuales: int
    total_empleados: int
    total_habitaciones: int
    total_plazas_camas: int
    total_ingresos_nacionales: int
    total_permanencias_nacionales: int
    total_ingresos_extranjeros: int
    total_permanencias_extranjeros: int
    datos_calculados: dict[str, Any]
    observaciones: str | None = None
    respaldo: str | None = None
    respaldo_nombre_original: str | None = None
    respaldo_mime_type: str | None = None
    respaldo_tamano_bytes: int | None = None
    respaldo_sha256: str | None = None
    respaldo_hmac: str | None = None
    respaldo_metadatos: dict[str, Any] | None = None
    registrado_por: int
    creado_en: datetime
    actualizado_en: datetime


class VerificacionRespaldoEstadisticaResponse(BaseModel):
    estadistica_id: int
    integro: bool
    respaldo_sha256: str
    motivos: list[str] = Field(default_factory=list)
