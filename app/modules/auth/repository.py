"""Repositorio de autenticación (Protocol + SQLAlchemy)."""

from datetime import UTC, datetime
from typing import Any, Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import EstadoUsuarioEnum, RolEnum
from app.modules.auth.models import TokenRevocado, Usuario


class AuthRepositoryProtocol(Protocol):
    def get_by_id(self, user_id: int) -> Any | None: ...
    def get_by_correo(self, correo: str) -> Any | None: ...
    def create_usuario(
        self,
        *,
        correo: str,
        password_hash: str,
        rol: RolEnum,
        estado: EstadoUsuarioEnum,
    ) -> Any: ...
    def save_usuario(self, usuario: Any) -> Any: ...
    def revoke_token(self, *, jti: str, expira_en: datetime) -> None: ...
    def is_token_revoked(self, jti: str) -> bool: ...


class SqlAlchemyAuthRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_by_id(self, user_id: int) -> Usuario | None:
        return self._db.get(Usuario, user_id)

    def get_by_correo(self, correo: str) -> Usuario | None:
        stmt = select(Usuario).where(Usuario.correo == correo.lower().strip())
        return self._db.scalar(stmt)

    def create_usuario(
        self,
        *,
        correo: str,
        password_hash: str,
        rol: RolEnum,
        estado: EstadoUsuarioEnum,
    ) -> Usuario:
        usuario = Usuario(
            correo=correo.lower().strip(),
            password_hash=password_hash,
            rol=rol,
            estado=estado,
        )
        self._db.add(usuario)
        self._db.commit()
        self._db.refresh(usuario)
        return usuario

    def save_usuario(self, usuario: Usuario) -> Usuario:
        usuario.actualizado_en = datetime.now(UTC)
        self._db.add(usuario)
        self._db.commit()
        self._db.refresh(usuario)
        return usuario

    def revoke_token(self, *, jti: str, expira_en: datetime) -> None:
        if self._db.get(TokenRevocado, jti) is None:
            self._db.add(TokenRevocado(jti=jti, expira_en=expira_en))
            self._db.commit()

    def is_token_revoked(self, jti: str) -> bool:
        return self._db.get(TokenRevocado, jti) is not None
