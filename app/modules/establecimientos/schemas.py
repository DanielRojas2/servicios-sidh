"""Esquemas Pydantic v2 para GerentePropietario y Establecimiento."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.enums import EstadoEstablecimientoEnum


class GerentePropietarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_usuario: int
    nombres: str
    ap_paterno: str
    ap_materno: str
    ci: str
    celular: str
    correo: EmailStr


class EstablecimientoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str | None = Field(default=None, min_length=2, max_length=100)
    direccion: str | None = Field(default=None, min_length=4, max_length=150)
    coordenadas: str | None = Field(default=None, min_length=3, max_length=150)
    contacto: str | None = Field(default=None, pattern=r"^\d{7,8}$")
    id_categoria: int | None = Field(default=None, gt=0)
    id_tipoestablecimiento: int | None = Field(default=None, gt=0)

    @field_validator("nombre", "direccion", "coordenadas")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else value


class EstablecimientoAdicionalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=2, max_length=100)
    direccion: str = Field(min_length=4, max_length=150)
    coordenadas: str = Field(min_length=3, max_length=150)
    contacto: str | None = Field(default=None, pattern=r"^\d{7,8}$")
    id_categoria: int = Field(gt=0)
    id_tipoestablecimiento: int = Field(gt=0)


class EstablecimientoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre: str
    direccion: str
    coordenadas: str
    contacto: str | None = None
    id_categoria: int
    id_tipoestablecimiento: int
    id_gerentepropietario: int
    gerente: GerentePropietarioResponse | None = None
    estado: EstadoEstablecimientoEnum
    observacion_revision: str | None = None
    aprobado_en: datetime | None = None
    creado_en: datetime
