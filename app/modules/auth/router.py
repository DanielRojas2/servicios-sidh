"""Endpoints FastAPI de autenticación y gestión de sesión."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rbac import CurrentUser, get_auth_repository, get_current_user
from app.modules.auditoria.repository import (
    AuditoriaRepositoryProtocol,
    SqlAlchemyAuditoriaRepository,
)
from app.modules.auth.repository import AuthRepositoryProtocol
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    TokenResponse,
    UsuarioMeResponse,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Autenticación"])


def get_auditoria_repository(db: Session = Depends(get_db)) -> AuditoriaRepositoryProtocol:
    return SqlAlchemyAuditoriaRepository(db)


def get_auth_service(
    auth_repo: AuthRepositoryProtocol = Depends(get_auth_repository),
    audit_repo: AuditoriaRepositoryProtocol = Depends(get_auditoria_repository),
) -> AuthService:
    return AuthService(auth_repo=auth_repo, audit_repo=audit_repo)


@router.post("/login", response_model=TokenResponse, summary="Iniciar sesión con JWT")
def login(
    payload: LoginRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    return service.login(correo=payload.correo, password=payload.password, ip_origen=ip)


@router.post("/refresh", response_model=TokenResponse, summary="Renovar token con rotación")
def refresh_token(
    payload: RefreshRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> TokenResponse:
    ip = request.client.host if request.client else None
    return service.refresh(refresh_token=payload.refresh_token, ip_origen=ip)


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Cerrar sesión y revocar JWT"
)
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: CurrentUser = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> None:
    ip = request.client.host if request.client else None
    service.logout(
        user_id=current_user.id,
        access_jti=current_user.jti,
        access_exp=current_user.exp,
        refresh_token=payload.refresh_token,
        ip_origen=ip,
    )


@router.get(
    "/me", response_model=UsuarioMeResponse, summary="Consultar perfil del usuario autenticado"
)
def get_me(
    current_user: CurrentUser = Depends(get_current_user),
    auth_repo: AuthRepositoryProtocol = Depends(get_auth_repository),
) -> UsuarioMeResponse:
    usuario = auth_repo.get_by_id(current_user.id)
    return UsuarioMeResponse.model_validate(usuario)


@router.post(
    "/change-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Cambiar contraseña aplicando política PISI",
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: CurrentUser = Depends(get_current_user),
    service: AuthService = Depends(get_auth_service),
) -> None:
    ip = request.client.host if request.client else None
    service.change_password(
        user_id=current_user.id,
        password_actual=payload.password_actual,
        password_nueva=payload.password_nueva,
        ip_origen=ip,
    )
