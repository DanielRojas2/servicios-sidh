"""Esquemas Pydantic v2 para Partes Diarias y Resumen Diario."""

from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import EstadoCivilEnum


class ParteDiariaCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre_completo: str = Field(min_length=2, max_length=150)
    procedencia: str | None = Field(default=None, max_length=100)
    nro_ci_pasaporte: str = Field(min_length=4, max_length=20, pattern=r"^[A-Za-z0-9\- ]+$")
    edad: int = Field(ge=1, le=100)
    estado_civil: EstadoCivilEnum
    id_habitacionestablecimiento: int = Field(gt=0)
    id_nacionalidad: int = Field(gt=0)
    id_profesion: int = Field(gt=0)
    fecha_ingreso: date | None = None
    hora_ingreso: time | None = None

    @field_validator("nombre_completo", "nro_ci_pasaporte")
    @classmethod
    def clean_required(cls, value: str) -> str:
        return value.strip()

    @field_validator("procedencia")
    @classmethod
    def clean_optional_procedencia(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None


class ParteDiariaSalidaRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fecha_salida: date | None = None
    hora_salida: time | None = None


class ParteDiariaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre_completo: str
    procedencia: str | None = None
    nro_ci_pasaporte: str
    edad: int
    estado_civil: EstadoCivilEnum
    id_habitacionestablecimiento: int
    id_nacionalidad: int
    id_profesion: int
    fecha_ingreso: date
    hora_ingreso: time
    fecha_salida: date | None = None
    hora_salida: time | None = None
    registrado_por: int
    creado_en: datetime


class ResumenDiarioResponse(BaseModel):
    """Estructura digital equivalente al formulario físico de Partes Diarias."""

    fecha: date
    establecimiento_id: int | None = None
    llegaron: list[ParteDiariaResponse]
    salieron: list[ParteDiariaResponse]
    permanecen: list[ParteDiariaResponse]
