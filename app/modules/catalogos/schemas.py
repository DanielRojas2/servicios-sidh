"""Esquemas Pydantic v2 para catálogos."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CategoriaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    categoria: str


class TipoEstablecimientoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo_establecimiento: str


class NacionalidadCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nacionalidad: str = Field(min_length=2, max_length=100)
    codificacion: str = Field(min_length=2, max_length=4, pattern=r"^[A-Za-z]{2,4}$")

    @field_validator("nacionalidad")
    @classmethod
    def clean_nombre(cls, value: str) -> str:
        return value.strip()

    @field_validator("codificacion")
    @classmethod
    def upper_code(cls, value: str) -> str:
        return value.strip().upper()


class NacionalidadResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nacionalidad: str
    codificacion: str


class ProfesionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    profesion: str = Field(min_length=2, max_length=100)

    @field_validator("profesion")
    @classmethod
    def clean_profesion(cls, value: str) -> str:
        return value.strip()


class ProfesionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    profesion: str


class TipoHabitacionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tipo_habitacion: str = Field(min_length=2, max_length=100)
    descripcion: str | None = Field(default=None, max_length=1000)

    @field_validator("tipo_habitacion")
    @classmethod
    def clean_tipo(cls, value: str) -> str:
        return value.strip()


class TipoHabitacionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo_habitacion: str
    descripcion: str | None = None
