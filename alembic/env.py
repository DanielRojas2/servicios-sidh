"""Entorno de migraciones Alembic conectado a los modelos SQLAlchemy y .env."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import get_settings
from app.core.database import Base

# Importación explícita de todos los modelos para autogenerate
from app.modules.auditoria.models import AuditoriaEvento  # noqa: F401
from app.modules.auth.models import TokenRevocado, Usuario  # noqa: F401
from app.modules.catalogos.models import (  # noqa: F401
    Categoria,
    Nacionalidad,
    Profesion,
    TipoEstablecimiento,
    TipoHabitacion,
)
from app.modules.dependientes.models import Dependiente  # noqa: F401
from app.modules.establecimientos.models import Establecimiento, GerentePropietario  # noqa: F401
from app.modules.estadisticas_hoteleras.models import EstadisticaHotelera  # noqa: F401
from app.modules.habitaciones.models import HabitacionEstablecimiento  # noqa: F401
from app.modules.partes_diarias.models import ParteDiaria, ParteDiariaDetalle  # noqa: F401

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

settings = get_settings()
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
