"""Orquestador CLI de seeders: python -m app.seeds.run_seeds."""

from app.core.database import get_session_factory
from app.seeds.admin_seed import seed_admin
from app.seeds.catalogos_seed import seed_catalogos
from app.seeds.categorias_seed import seed_categorias


def run_all_seeds() -> None:
    session_factory = get_session_factory()
    with session_factory() as db:
        cats = seed_categorias(db)
        catalogos = seed_catalogos(db)
        admin_created = seed_admin(db)
    print(
        f"Seeders ejecutados -> categorias={cats}, catalogos={catalogos}, "
        f"admin_creado={admin_created}"
    )


if __name__ == "__main__":
    run_all_seeds()
