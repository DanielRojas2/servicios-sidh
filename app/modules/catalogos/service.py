"""Servicio de catálogos y reglas de dominio de clasificación."""

from typing import Any

from app.core.exceptions import BusinessRuleError, ConflictError
from app.modules.catalogos.repository import CatalogosRepositoryProtocol

CATEGORIAS_SOLO_ALOJAMIENTO = frozenset({"A", "B"})


def validate_categoria_para_tipo_establecimiento(
    *, categoria_nombre: str, tipo_establecimiento_nombre: str
) -> None:
    """Regla de negocio: Las categorías A y B solo se usan en Alojamientos."""
    cat_norm = categoria_nombre.strip().upper()
    tipo_norm = tipo_establecimiento_nombre.strip().lower()
    es_alojamiento = tipo_norm == "alojamiento"
    es_categoria_ab = cat_norm in CATEGORIAS_SOLO_ALOJAMIENTO

    if es_categoria_ab and not es_alojamiento:
        raise BusinessRuleError(
            f"La categoría '{categoria_nombre}' solo puede utilizarse en establecimientos "
            "de tipo Alojamiento."
        )
    if es_alojamiento and not es_categoria_ab:
        raise BusinessRuleError(
            "Los establecimientos de tipo Alojamiento solo pueden clasificarse con "
            "categoría 'A' o 'B'."
        )


class CatalogosService:
    def __init__(self, repo: CatalogosRepositoryProtocol):
        self._repo = repo

    def list_categorias(self) -> list[Any]:
        return self._repo.list_categorias()

    def list_tipos_establecimiento(self) -> list[Any]:
        return self._repo.list_tipos_establecimiento()

    def list_nacionalidades(self) -> list[Any]:
        return self._repo.list_nacionalidades()

    def create_nacionalidad(self, *, nacionalidad: str, codificacion: str) -> Any:
        if self._repo.get_nacionalidad_by_nombre_or_code(nacionalidad, codificacion) is not None:
            raise ConflictError(
                f"Ya existe una nacionalidad registrada con nombre '{nacionalidad}' "
                f"o codificación '{codificacion}'."
            )
        return self._repo.create_nacionalidad(nacionalidad=nacionalidad, codificacion=codificacion)

    def list_profesiones(self) -> list[Any]:
        return self._repo.list_profesiones()

    def create_profesion(self, *, profesion: str) -> Any:
        if self._repo.get_profesion_by_nombre(profesion) is not None:
            raise ConflictError(f"La profesión '{profesion}' ya se encuentra registrada.")
        return self._repo.create_profesion(profesion=profesion)

    def list_tipos_habitacion(self) -> list[Any]:
        return self._repo.list_tipos_habitacion()

    def create_tipo_habitacion(self, *, tipo_habitacion: str, descripcion: str | None) -> Any:
        if self._repo.get_tipo_habitacion_by_nombre(tipo_habitacion) is not None:
            raise ConflictError(
                f"El tipo de habitación '{tipo_habitacion}' ya se encuentra registrado."
            )
        return self._repo.create_tipo_habitacion(
            tipo_habitacion=tipo_habitacion, descripcion=descripcion
        )
