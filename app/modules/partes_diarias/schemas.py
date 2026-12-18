"""Esquemas Pydantic v2 Maestro-Detalle para Partes Diarias, S/M y Respaldo."""

from datetime import date, datetime, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import EstadoCivilEnum, TipoMovimientoEnum


class ParteDiariaDetalleCreate(BaseModel):
    """Fila individual de movimiento dentro del formulario de Parte Diaria."""

    model_config = ConfigDict(extra="forbid")

    tipo_movimiento: TipoMovimientoEnum
    hora_movimiento: time | None = None
    nombre_completo: str = Field(min_length=2, max_length=150)
    procedencia: str | None = Field(default=None, max_length=100)
    nro_ci_pasaporte: str | None = Field(
        default=None, min_length=4, max_length=20, pattern=r"^[A-Za-z0-9\- ]+$"
    )
    edad: int | None = Field(default=None, ge=1, le=100)
    estado_civil: EstadoCivilEnum | None = None
    id_habitacionestablecimiento: int | None = Field(default=None, gt=0)
    id_nacionalidad: int | None = Field(default=None, gt=0)
    id_profesion: int | None = Field(default=None, gt=0)

    @field_validator("nombre_completo")
    @classmethod
    def clean_nombre(cls, value: str) -> str:
        return value.strip()

    @field_validator("nro_ci_pasaporte", "procedencia")
    @classmethod
    def clean_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_required_by_tipo(self) -> "ParteDiariaDetalleCreate":
        if self.tipo_movimiento == TipoMovimientoEnum.LLEGO:
            missing = [
                campo
                for campo, val in (
                    ("nro_ci_pasaporte", self.nro_ci_pasaporte),
                    ("edad", self.edad),
                    ("estado_civil", self.estado_civil),
                    ("id_habitacionestablecimiento", self.id_habitacionestablecimiento),
                    ("id_nacionalidad", self.id_nacionalidad),
                    ("id_profesion", self.id_profesion),
                )
                if val is None
            ]
            if missing:
                raise ValueError(
                    f"Para tipo_movimiento='LLEGO' son obligatorios: {', '.join(missing)}."
                )
        elif self.tipo_movimiento == TipoMovimientoEnum.PERMANECE:
            missing = [
                campo
                for campo, val in (
                    ("id_habitacionestablecimiento", self.id_habitacionestablecimiento),
                    ("id_nacionalidad", self.id_nacionalidad),
                )
                if val is None
            ]
            if missing:
                raise ValueError(
                    f"Para tipo_movimiento='PERMANECE' son obligatorios: {', '.join(missing)}."
                )
        return self


class ParteDiariaCreate(BaseModel):
    """Carga completa de la Parte Diaria de un establecimiento para una fecha."""

    model_config = ConfigDict(extra="forbid")

    id_establecimiento: int = Field(gt=0)
    fecha: date | None = None
    sin_movimiento: bool = False
    observaciones: str | None = Field(default=None, max_length=500)
    detalles: list[ParteDiariaDetalleCreate] = Field(default_factory=list)

    @field_validator("observaciones")
    @classmethod
    def clean_obs(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @model_validator(mode="after")
    def validate_sin_movimiento_consistency(self) -> "ParteDiariaCreate":
        if self.sin_movimiento and self.detalles:
            raise ValueError(
                "Una Parte Diaria marcada como Sin Movimiento (S/M) no puede contener detalles."
            )
        if not self.sin_movimiento and not self.detalles:
            raise ValueError(
                "Debe incluir al menos un movimiento en 'detalles' o marcar "
                "'sin_movimiento=true' (S/M)."
            )
        return self


class ParteDiariaDetalleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_partediaria: int
    tipo_movimiento: TipoMovimientoEnum
    hora_movimiento: time | None = None
    nombre_completo: str
    procedencia: str | None = None
    nro_ci_pasaporte: str | None = None
    edad: int | None = None
    estado_civil: EstadoCivilEnum | None = None
    id_habitacionestablecimiento: int | None = None
    id_nacionalidad: int | None = None
    id_profesion: int | None = None


class RespaldoInfoResponse(BaseModel):
    respaldo: str
    respaldo_nombre_original: str
    respaldo_mime_type: str
    respaldo_tamano_bytes: int
    respaldo_sha256: str
    respaldo_hmac: str
    respaldo_metadatos: dict[str, Any] | None = None


class ParteDiariaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_establecimiento: int
    fecha: date
    sin_movimiento: bool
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
    detalles: list[ParteDiariaDetalleResponse] = Field(default_factory=list)


class VerificacionRespaldoResponse(BaseModel):
    parte_id: int
    integro: bool
    respaldo_sha256: str
    motivos: list[str] = Field(default_factory=list)


class ResumenDiarioResponse(BaseModel):
    """Vista agrupada equivalente al formulario físico (Llegaron, Salieron, Permanecen o S/M)."""

    id_partediaria: int | None = None
    fecha: date
    id_establecimiento: int
    sin_movimiento: bool
    observaciones: str | None = None
    respaldo: str | None = None
    respaldo_sha256: str | None = None
    llegaron: list[ParteDiariaDetalleResponse] = Field(default_factory=list)
    salieron: list[ParteDiariaDetalleResponse] = Field(default_factory=list)
    permanecen: list[ParteDiariaDetalleResponse] = Field(default_factory=list)
