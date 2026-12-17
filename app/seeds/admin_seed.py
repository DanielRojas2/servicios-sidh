"""Seeder idempotente para crear el usuario Administrador inicial desde .env."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.enums import EstadoUsuarioEnum, RolEnum
from app.core.security import hash_password, validate_password_policy
from app.modules.auth.models import Usuario


def seed_admin(db: Session) -> bool:
    """Crea el usuario ADMIN inicial si no existe; retorna True si fue creado."""
    settings = get_settings()
    correo = settings.FIRST_ADMIN_EMAIL.lower().strip()
    existente = db.scalar(select(Usuario).where(Usuario.correo == correo))
    if existente is not None:
        return False

    validate_password_policy(settings.FIRST_ADMIN_PASSWORD)
    admin = Usuario(
        correo=correo,
        password_hash=hash_password(settings.FIRST_ADMIN_PASSWORD),
        rol=RolEnum.ADMIN,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    db.add(admin)
    db.commit()
    return True
