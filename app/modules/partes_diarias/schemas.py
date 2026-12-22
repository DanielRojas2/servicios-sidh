"""Esquemas Pydantic v2 Maestro-Detalle para Partes Diarias, S/M, Respaldo y Ocupación."""

from datetime import date, datetime, time
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.enums import (
    EstadoCivilEnum,
    EstadoHabitacionEnum,
    EstadoParteDiariaEnum,
    TipoMovimientoEnum,
)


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
    id_habitacionestablecimiento: int = Field(gt=0)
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
            if self.id_nacionalidad is None:
                raise ValueError(
                    "Para tipo_movimiento='PERMANECE' es obligatorio: id_nacionalidad."
                )
        return self


class ParteDiariaCreate(BaseModel):
    """Carga completa de la Parte Diaria de un establecimiento para una fecha."""

    model_config = ConfigDict(extra="forbid")

    id_establecimiento: int = Field(gt=0)
    fecha: date | None = None
    sin_movimiento: bool = False
    autocompletar_permanecen: bool = False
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
        if not self.sin_movimiento and not self.detalles and not self.autocompletar_permanecen:
            raise ValueError(
                "Debe incluir al menos un movimiento en 'detalles', activar "
                "'autocompletar_permanecen=true' o marcar 'sin_movimiento=true' (S/M)."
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
    registrado_por: int | None = None
    creado_en: datetime | None = None


class ParteDiariaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_establecimiento: int
    fecha: date
    estado: EstadoParteDiariaEnum = EstadoParteDiariaEnum.ENVIADA
    version: int = 1
    sin_movimiento: bool
    observaciones: str | None = None
    enviada_en: datetime | None = None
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
    respaldo_nombre_original: str | None = None
    respaldo_mime_type: str | None = None
    respaldo_sha256: str | None = None
    llegaron: list[ParteDiariaDetalleResponse] = Field(default_factory=list)
    salieron: list[ParteDiariaDetalleResponse] = Field(default_factory=list)
    permanecen: list[ParteDiariaDetalleResponse] = Field(default_factory=list)


class HuespedOcupanteResponse(BaseModel):
    nombre_completo: str
    id_habitacionestablecimiento: int
    nro_pieza: str
    id_nacionalidad: int | None = None
    nro_ci_pasaporte: str | None = None


class HabitacionOcupacionResponse(BaseModel):
    id: int
    nro_pieza: str
    tipo_habitacion: str | None = None
    capacidad_maxima: int
    ocupantes_actuales: int
    estado: EstadoHabitacionEnum
    huespedes_actuales: list[HuespedOcupanteResponse] = Field(default_factory=list)


class EstadoHabitacionesEstablecimientoResponse(BaseModel):
    id_establecimiento: int
    ultima_fecha_parte: date | None = None
    habitaciones_ocupadas: list[HabitacionOcupacionResponse] = Field(default_factory=list)
    habitaciones_libres: list[HabitacionOcupacionResponse] = Field(default_factory=list)


class SalidaPrevisualizacionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_habitacionestablecimiento: int = Field(gt=0)
    nombre_completo: str = Field(min_length=2, max_length=150)

    @field_validator("nombre_completo")
    @classmethod
    def clean_nombre(cls, value: str) -> str:
        return value.strip()


class PrevisualizarMovimientosRequest(BaseModel):
    """Lista de salidas que el usuario está marcando para previsualizar permanencias y libres."""

    model_config = ConfigDict(extra="forbid")

    salidas: list[SalidaPrevisualizacionInput] = Field(default_factory=list)


class PrevisualizarMovimientosResponse(BaseModel):
    id_establecimiento: int
    habitaciones_ocupadas: list[HabitacionOcupacionResponse] = Field(default_factory=list)
    habitaciones_con_permanencia: list[HabitacionOcupacionResponse] = Field(default_factory=list)
    habitaciones_que_quedan_libres: list[HabitacionOcupacionResponse] = Field(default_factory=list)
    permanecen_sugeridos: list[HuespedOcupanteResponse] = Field(default_factory=list)


class BorradorCabeceraUpdate(BaseModel):
    """Actualiza S/M u observaciones en el borrador con control de concurrencia optimista."""

    model_config = ConfigDict(extra="forbid")

    fecha: date | None = None
    sin_movimiento: bool | None = None
    observaciones: str | None = Field(default=None, max_length=500)
    version_esperada: int | None = Field(default=None, ge=1)


class BorradorEnviarRequest(BaseModel):
    """Cierre y envío definitivo del borrador antes de las 12:00 PM del día siguiente."""

    model_config = ConfigDict(extra="forbid")

    fecha: date | None = None
    version_esperada: int | None = Field(default=None, ge=1)
    autocompletar_permanecen: bool = False
    requerir_respaldo: bool = False


class BorradorEstadoResponse(BaseModel):
    """Respuesta de borrador colaborativo con metadatos de ventana horaria (06:00-11:59) y caché."""

    id_establecimiento: int
    fecha_jornada: date
    ventana_inicio: datetime
    ventana_fin: datetime
    plazo_limite_envio: datetime
    en_plazo: bool
    segundos_restantes: int
    desde_cache: bool = False
    parte_diaria: ParteDiariaResponse | None = None
