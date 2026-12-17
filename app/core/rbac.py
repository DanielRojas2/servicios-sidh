"""Dependencias de autenticación JWT y control de acceso RBAC."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.enums import EstadoUsuarioEnum, RolEnum
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_token
from app.modules.auth.repository import AuthRepositoryProtocol, SqlAlchemyAuthRepository

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(slots=True)
class CurrentUser:
    id: int
    correo: str
    rol: RolEnum
    estado: EstadoUsuarioEnum
    jti: str
    exp: datetime


def get_auth_repository(db: Session = Depends(get_db)) -> AuthRepositoryProtocol:
    return SqlAlchemyAuthRepository(db)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    auth_repo: AuthRepositoryProtocol = Depends(get_auth_repository),
) -> CurrentUser:
    """Valida JWT Bearer, revocación y estado ACTIVO del usuario."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Se requiere token Bearer de autenticación.")

    payload = decode_token(credentials.credentials, expected_type="access")
    jti = str(payload["jti"])
    if auth_repo.is_token_revoked(jti):
        raise AuthenticationError("La sesión ha sido revocada.", error_code="TOKEN_REVOKED")

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise AuthenticationError("Identificador de usuario inválido en el token.") from exc

    usuario = auth_repo.get_by_id(user_id)
    if usuario is None:
        raise AuthenticationError("Usuario no encontrado.")
    if usuario.estado != EstadoUsuarioEnum.ACTIVO:
        raise AuthorizationError(
            f"La cuenta no se encuentra activa (estado actual: {usuario.estado.value})."
        )

    return CurrentUser(
        id=usuario.id,
        correo=usuario.correo,
        rol=usuario.rol,
        estado=usuario.estado,
        jti=jti,
        exp=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
    )


def require_roles(*allowed_roles: RolEnum) -> Callable[[CurrentUser], CurrentUser]:
    """Fábrica de dependencia RBAC que exige uno de los roles permitidos."""

    def _checker(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.rol not in allowed_roles:
            raise AuthorizationError("No tiene permisos suficientes para realizar esta operación.")
        return current_user

    return _checker
