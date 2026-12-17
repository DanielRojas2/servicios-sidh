"""Esquemas Pydantic v2 para habitaciones y habitaciones por establecimiento."""

from pydantic import BaseModel, ConfigDict, Field


class HabitacionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    descripcion: str = Field(min_length=2, max_length=1000)
    id_tipohabitacion: int = Field(gt=0)


class HabitacionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    descripcion: str
    id_tipohabitacion: int


class HabitacionEstablecimientoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_habitacion: int = Field(gt=0)
    nro_pieza: str | None = Field(default=None, max_length=20)
    descripcion: str | None = Field(default=None, max_length=1000)


class HabitacionEstablecimientoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_establecimiento: int
    id_habitacion: int
    nro_pieza: str | None = None
    descripcion: str | None = None
