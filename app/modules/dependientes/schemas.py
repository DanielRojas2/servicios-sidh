"""Esquemas Pydantic v2 para Dependientes."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.core.enums import EstadoUsuarioEnum


class DependienteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombres: str = Field(min_length=2, max_length=50)
    ap_paterno: str = Field(min_length=2, max_length=50)
    ap_materno: str = Field(min_length=2, max_length=50)
    ci: str = Field(min_length=4, max_length=10, pattern=r"^[A-Za-z0-9\-]+$")
    celular: str = Field(pattern=r"^\d{8}$")
    correo: EmailStr
    password: str = Field(min_length=10, max_length=128)
    id_establecimiento: int = Field(gt=0)

    @field_validator("nombres", "ap_paterno", "ap_materno", "ci")
    @classmethod
    def clean_str(cls, value: str) -> str:
        return value.strip()


class DependienteEstadoUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    estado: EstadoUsuarioEnum


class DependienteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    id_usuario: int
    nombres: str
    ap_paterno: str
    ap_materno: str
    ci: str
    celular: str
    correo: EmailStr
    id_establecimiento: int
