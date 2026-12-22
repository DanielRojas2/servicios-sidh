"""Esquemas Pydantic v2 para habitaciones con capacidad máxima y estado LIBRE/OCUPADA."""

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.enums import EstadoHabitacionEnum
from app.modules.catalogos.schemas import TipoHabitacionResponse


class HabitacionEstablecimientoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_tipohabitacion: int = Field(gt=0)
    nro_pieza: str = Field(min_length=1, max_length=20)
    capacidad_maxima: int = Field(default=1, ge=1, le=50)
    descripcion: str | None = Field(default=None, max_length=1000)

    @field_validator("nro_pieza")
    @classmethod
    def clean_pieza(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El número de pieza no puede estar vacío.")
        return cleaned


class HabitacionEstablecimientoLoteCreate(BaseModel):
    """Permite registrar varias piezas del mismo tipo y capacidad en una sola operación."""

    model_config = ConfigDict(extra="forbid")

    id_tipohabitacion: int = Field(gt=0)
    nros_pieza: list[str] = Field(min_length=1, max_length=100)
    capacidad_maxima: int = Field(default=1, ge=1, le=50)
    descripcion: str | None = Field(default=None, max_length=1000)

    @field_validator("nros_pieza")
    @classmethod
    def clean_and_deduplicate(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for raw in values:
            item = raw.strip()
            if not item or len(item) > 20:
                raise ValueError("Cada número de pieza debe tener entre 1 y 20 caracteres.")
            key = item.lower()
            if key in seen:
                raise ValueError(f"El número de pieza '{item}' está repetido en el lote.")
            seen.add(key)
            cleaned.append(item)
        return cleaned


class HabitacionEstablecimientoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_tipohabitacion: int | None = Field(default=None, gt=0)
    nro_pieza: str | None = Field(default=None, min_length=1, max_length=20)
    capacidad_maxima: int | None = Field(default=None, ge=1, le=50)
    estado: EstadoHabitacionEnum | None = None
    descripcion: str | None = Field(default=None, max_length=1000)

    @field_validator("nro_pieza")
    @classmethod
    def clean_optional_pieza(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("El número de pieza no puede estar vacío.")
        return cleaned


class HabitacionEstablecimientoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_establecimiento: int
    id_tipohabitacion: int
    nro_pieza: str
    capacidad_maxima: int
    ocupantes_actuales: int
    estado: EstadoHabitacionEnum
    descripcion: str | None = None
    tipo_habitacion: TipoHabitacionResponse | None = None
