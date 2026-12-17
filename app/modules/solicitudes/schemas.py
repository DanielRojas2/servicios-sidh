"""Esquemas Pydantic v2 para solicitudes de acceso y aprobación administrativa."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.modules.establecimientos.schemas import (
    EstablecimientoResponse,
    GerentePropietarioResponse,
)


class GerenteSolicitudInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombres: str = Field(min_length=2, max_length=50)
    ap_paterno: str = Field(min_length=2, max_length=50)
    ap_materno: str = Field(min_length=2, max_length=50)
    ci: str = Field(min_length=4, max_length=10, pattern=r"^[A-Za-z0-9\-]+$")
    celular: str = Field(pattern=r"^\d{8}$", description="Número celular boliviano de 8 dígitos")
    correo: EmailStr
    password: str = Field(min_length=10, max_length=128)

    @field_validator("nombres", "ap_paterno", "ap_materno", "ci")
    @classmethod
    def clean_str(cls, value: str) -> str:
        return value.strip()


class EstablecimientoSolicitudInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre: str = Field(min_length=2, max_length=100)
    direccion: str = Field(min_length=4, max_length=150)
    coordenadas: str = Field(min_length=3, max_length=150)
    contacto: str | None = Field(default=None, pattern=r"^\d{7,8}$")
    id_categoria: int = Field(gt=0)
    id_tipoestablecimiento: int = Field(gt=0)

    @field_validator("nombre", "direccion", "coordenadas")
    @classmethod
    def clean_str(cls, value: str) -> str:
        return value.strip()


class SolicitudAccesoRequest(BaseModel):
    """Payload público que combina datos del Gerente/Propietario y su Establecimiento."""

    model_config = ConfigDict(extra="forbid")

    gerente: GerenteSolicitudInput
    establecimiento: EstablecimientoSolicitudInput


class SolicitudAccesoResponse(BaseModel):
    mensaje: str
    gerente: GerentePropietarioResponse
    establecimiento: EstablecimientoResponse


class RevisionSolicitudRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observacion: str | None = Field(default=None, max_length=500)
