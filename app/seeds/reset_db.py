"""Utilidad CLI para restablecer la base de datos de desarrollo/pruebas y recargar seeders.

Bloqueada automáticamente en ENVIRONMENT="production" (OWASP / ISO 27001 / PISI).

Uso:
    python -m app.seeds.reset_db --yes
    python -m app.seeds.reset_db --yes --only-operacionales
    python -m app.seeds.reset_db --yes --no-seed
"""

import argparse
import shutil
import sys
from pathlib import Path

from sqlalchemy import text

from app.core.cache import get_draft_cache
from app.core.config import get_settings
from app.core.database import get_session_factory
from app.seeds.run_seeds import run_all_seeds

ALL_TABLES: tuple[str, ...] = (
    "estadisticas_hoteleras",
    "partes_diarias_detalle",
    "partes_diarias",
    "habitaciones_establecimiento",
    "dependientes",
    "establecimientos",
    "gerentes_propietarios",
    "auditoria_eventos",
    "tokens_revocados",
    "usuarios",
    "categorias",
    "tipos_establecimiento",
    "nacionalidades",
    "profesiones",
    "tipos_habitaciones",
)

OPERATIONAL_TABLES: tuple[str, ...] = (
    "estadisticas_hoteleras",
    "partes_diarias_detalle",
    "partes_diarias",
    "habitaciones_establecimiento",
    "dependientes",
    "establecimientos",
    "gerentes_propietarios",
    "auditoria_eventos",
    "tokens_revocados",
)


def _clear_uploads_dir(respaldos_dir: str) -> None:
    path = Path(respaldos_dir)
    if path.exists() and path.is_dir():
        shutil.rmtree(path)
        path.mkdir(parents=True, exist_ok=True)


def reset_database(
    *,
    only_operacionales: bool = False,
    reseed: bool = True,
    keep_uploads: bool = False,
) -> dict[str, object]:
    """Limpia las tablas de PostgreSQL (RESTART IDENTITY CASCADE) y recarga seeders."""
    settings = get_settings()
    if settings.is_production:
        raise RuntimeError(
            "OPERACIÓN BLOQUEADA: No se permite restablecer la base de datos en producción."
        )

    session_factory = get_session_factory()
    tables = OPERATIONAL_TABLES if only_operacionales else ALL_TABLES
    quoted = ", ".join(tables)

    with session_factory() as db:
        db.execute(text(f"TRUNCATE TABLE {quoted} RESTART IDENTITY CASCADE"))
        if only_operacionales:
            db.execute(text("DELETE FROM usuarios WHERE rol != 'ADMIN'"))
        db.commit()

    get_draft_cache().clear()
    if not keep_uploads:
        _clear_uploads_dir(settings.RESPALDOS_DIR)

    if reseed:
        run_all_seeds()

    return {
        "modo": "operacionales" if only_operacionales else "completo",
        "tablas_limpiadas": len(tables),
        "seeders_recargados": reseed,
        "uploads_limpiados": not keep_uploads,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Restablece la base de datos SIDH después de pruebas locales."
    )
    parser.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Confirmar automáticamente sin pedir interacción en consola.",
    )
    parser.add_argument(
        "--only-operacionales",
        action="store_true",
        help=(
            "Limpia solo datos operativos (establecimientos, partes, usuarios no admin) "
            "conservando catálogos."
        ),
    )
    parser.add_argument(
        "--no-seed",
        action="store_true",
        help="No ejecutar seeders después de limpiar la base de datos.",
    )
    parser.add_argument(
        "--keep-uploads",
        action="store_true",
        help="Conservar archivos subidos en la carpeta de respaldos.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.is_production:
        print(
            "ERROR: Operación bloqueada en ENVIRONMENT=production.",
            file=sys.stderr,
        )
        return 1

    if not args.yes:
        confirm = input(
            "ATENCIÓN: Esto eliminará los datos de la BD local. Escribe 'RESET' para continuar: "
        ).strip()
        if confirm != "RESET":
            print("Operación cancelada.")
            return 1

    resumen = reset_database(
        only_operacionales=args.only_operacionales,
        reseed=not args.no_seed,
        keep_uploads=args.keep_uploads,
    )
    print(f"Base de datos restablecida correctamente -> {resumen}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
