"""Seeder idempotente para la tabla Categoria.

Categorías requeridas: 5 estrellas, 4 estrellas, 3 estrellas, 2 estrellas, 1 estrella, A, B.
Regla de negocio: A y B se usan exclusivamente en Alojamientos.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalogos.models import Categoria

CATEGORIAS_INICIALES: tuple[str, ...] = (
    "5 estrellas",
    "4 estrellas",
    "3 estrellas",
    "2 estrellas",
    "1 estrella",
    "A",
    "B",
)


def seed_categorias(db: Session) -> int:
    """Inserta las categorías faltantes y retorna el número de registros creados."""
    existentes = set(db.scalars(select(Categoria.categoria)).all())
    creadas = 0
    for nombre in CATEGORIAS_INICIALES:
        if nombre not in existentes:
            db.add(Categoria(categoria=nombre))
            creadas += 1
    if creadas:
        db.commit()
    return creadas
