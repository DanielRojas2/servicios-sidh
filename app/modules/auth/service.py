"""Servicio de autenticación con bloqueo por intentos fallidos, JWT y auditoría."""

from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.core.enums import EstadoUsuarioEnum
from app.core.exceptions import (
    AccountLockedError,
    AuthenticationError,
    AuthorizationError,
)
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    mask_pii,
    validate_password_policy,
    verify_password,
)
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.repository import AuthRepositoryProtocol
from app.modules.auth.schemas import TokenResponse


class AuthService:
    """Lógica de negocio de autenticación (OWASP 2025 / ISO 27001 / PISI)."""

    def __init__(
        self,
        auth_repo: AuthRepositoryProtocol,
        audit_repo: AuditoriaRepositoryProtocol,
    ):
        self._auth_repo = auth_repo
        self._audit_repo = audit_repo

    def login(self, *, correo: str, password: str, ip_origen: str | None = None) -> TokenResponse:
        settings = get_settings()
        usuario = self._auth_repo.get_by_correo(correo)
        now = datetime.now(UTC)

        if usuario is None:
            self._audit_repo.registrar(
                usuario_id=None,
                accion="LOGIN_FALLIDO",
                entidad="Usuario",
                ip_origen=ip_origen,
                detalle_sanitizado={"correo": mask_pii(correo), "motivo": "credenciales_invalidas"},
            )
            raise AuthenticationError("Credenciales inválidas.")

        if usuario.bloqueado_hasta and usuario.bloqueado_hasta > now:
            raise AccountLockedError(
                "Cuenta temporalmente bloqueada por múltiples intentos fallidos."
            )

        if not verify_password(password, usuario.password_hash):
            usuario.intentos_fallidos += 1
            if usuario.intentos_fallidos >= settings.MAX_LOGIN_ATTEMPTS:
                usuario.bloqueado_hasta = now + timedelta(minutes=settings.LOCKOUT_MINUTES)
            self._auth_repo.save_usuario(usuario)
            self._audit_repo.registrar(
                usuario_id=usuario.id,
                accion="LOGIN_FALLIDO",
                entidad="Usuario",
                entidad_id=str(usuario.id),
                ip_origen=ip_origen,
                detalle_sanitizado={"intentos_fallidos": usuario.intentos_fallidos},
            )
            raise AuthenticationError("Credenciales inválidas.")

        if usuario.estado != EstadoUsuarioEnum.ACTIVO:
            self._audit_repo.registrar(
                usuario_id=usuario.id,
                accion="LOGIN_BLOQUEADO_ESTADO",
                entidad="Usuario",
                entidad_id=str(usuario.id),
                ip_origen=ip_origen,
                detalle_sanitizado={"estado": usuario.estado.value},
            )
            raise AuthorizationError(
                f"La cuenta no está habilitada para ingresar (estado: {usuario.estado.value})."
            )

        usuario.intentos_fallidos = 0
        usuario.bloqueado_hasta = None
        usuario.ultimo_acceso = now
        self._auth_repo.save_usuario(usuario)

        access_token, _, _ = create_access_token(user_id=usuario.id, rol=usuario.rol)
        refresh_token, _, _ = create_refresh_token(user_id=usuario.id, rol=usuario.rol)

        self._audit_repo.registrar(
            usuario_id=usuario.id,
            accion="LOGIN_EXITOSO",
            entidad="Usuario",
            entidad_id=str(usuario.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"rol": usuario.rol.value},
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    def refresh(self, *, refresh_token: str, ip_origen: str | None = None) -> TokenResponse:
        settings = get_settings()
        payload = decode_token(refresh_token, expected_type="refresh")
        jti = str(payload["jti"])
        if self._auth_repo.is_token_revoked(jti):
            raise AuthenticationError(
                "El refresh token ya fue revocado.", error_code="TOKEN_REVOKED"
            )

        user_id = int(payload["sub"])
        usuario = self._auth_repo.get_by_id(user_id)
        if usuario is None or usuario.estado != EstadoUsuarioEnum.ACTIVO:
            raise AuthenticationError("Usuario inactivo o inexistente.")

        # Rotación segura: revocar el refresh token usado
        exp = datetime.fromtimestamp(int(payload["exp"]), tz=UTC)
        self._auth_repo.revoke_token(jti=jti, expira_en=exp)

        new_access, _, _ = create_access_token(user_id=usuario.id, rol=usuario.rol)
        new_refresh, _, _ = create_refresh_token(user_id=usuario.id, rol=usuario.rol)

        self._audit_repo.registrar(
            usuario_id=usuario.id,
            accion="TOKEN_RENOVADO",
            entidad="Usuario",
            entidad_id=str(usuario.id),
            ip_origen=ip_origen,
        )
        return TokenResponse(
            access_token=new_access,
            refresh_token=new_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    def logout(
        self,
        *,
        user_id: int,
        access_jti: str,
        access_exp: datetime,
        refresh_token: str | None = None,
        ip_origen: str | None = None,
    ) -> None:
        self._auth_repo.revoke_token(jti=access_jti, expira_en=access_exp)
        if refresh_token:
            payload = decode_token(refresh_token, expected_type="refresh")
            self._auth_repo.revoke_token(
                jti=str(payload["jti"]),
                expira_en=datetime.fromtimestamp(int(payload["exp"]), tz=UTC),
            )
        self._audit_repo.registrar(
            usuario_id=user_id,
            accion="LOGOUT",
            entidad="Usuario",
            entidad_id=str(user_id),
            ip_origen=ip_origen,
        )

    def change_password(
        self,
        *,
        user_id: int,
        password_actual: str,
        password_nueva: str,
        ip_origen: str | None = None,
    ) -> None:
        usuario = self._auth_repo.get_by_id(user_id)
        if usuario is None:
            raise AuthenticationError("Usuario no encontrado.")
        if not verify_password(password_actual, usuario.password_hash):
            raise AuthenticationError("La contraseña actual es incorrecta.")
        validate_password_policy(password_nueva)
        usuario.password_hash = hash_password(password_nueva)
        self._auth_repo.save_usuario(usuario)
        self._audit_repo.registrar(
            usuario_id=user_id,
            accion="CAMBIO_PASSWORD",
            entidad="Usuario",
            entidad_id=str(user_id),
            ip_origen=ip_origen,
        )
