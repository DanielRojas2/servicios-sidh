"""Servicios criptográficos, Argon2id, JWT (RFC 7519) y políticas PISI/ISO 27001."""

import re
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from app.core.config import get_settings
from app.core.enums import RolEnum
from app.core.exceptions import AuthenticationError, BusinessRuleError

_ph = PasswordHasher(
    time_cost=2,
    memory_cost=65536,
    parallelism=2,
    hash_len=32,
    salt_len=16,
)

_PASSWORD_UPPER_RE = re.compile(r"[A-Z]")
_PASSWORD_LOWER_RE = re.compile(r"[a-z]")
_PASSWORD_DIGIT_RE = re.compile(r"\d")
_PASSWORD_SPECIAL_RE = re.compile(r"[^A-Za-z0-9]")


def validate_password_policy(password: str) -> None:
    """Política de contraseñas seguras según PISI / ISO 27001 / OWASP."""
    if len(password) < 10:
        raise BusinessRuleError("La contraseña debe tener al menos 10 caracteres.")
    if not _PASSWORD_UPPER_RE.search(password):
        raise BusinessRuleError("La contraseña debe incluir al menos una letra mayúscula.")
    if not _PASSWORD_LOWER_RE.search(password):
        raise BusinessRuleError("La contraseña debe incluir al menos una letra minúscula.")
    if not _PASSWORD_DIGIT_RE.search(password):
        raise BusinessRuleError("La contraseña debe incluir al menos un dígito.")
    if not _PASSWORD_SPECIAL_RE.search(password):
        raise BusinessRuleError("La contraseña debe incluir al menos un carácter especial.")


def hash_password(password: str) -> str:
    """Genera hash Argon2id de una contraseña."""
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verifica contraseña en tiempo constante con Argon2id."""
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_token(
    *,
    subject: str,
    rol: RolEnum,
    token_type: str,
    expires_delta: timedelta,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, str, datetime]:
    """Crea un JWT firmado con JTI único y devuelve (token, jti, exp)."""
    settings = get_settings()
    now = datetime.now(UTC)
    exp = now + expires_delta
    jti = str(uuid4())
    payload: dict[str, Any] = {
        "sub": subject,
        "rol": rol.value,
        "type": token_type,
        "jti": jti,
        "iss": settings.APP_NAME,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    if extra_claims:
        payload.update(extra_claims)
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, jti, exp


def create_access_token(
    *,
    user_id: int,
    rol: RolEnum,
    extra_claims: dict[str, Any] | None = None,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    return create_token(
        subject=str(user_id),
        rol=rol,
        token_type="access",  # noqa: S106
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        extra_claims=extra_claims,
    )


def create_refresh_token(
    *,
    user_id: int,
    rol: RolEnum,
) -> tuple[str, str, datetime]:
    settings = get_settings()
    return create_token(
        subject=str(user_id),
        rol=rol,
        token_type="refresh",  # noqa: S106
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str, *, expected_type: str | None = None) -> dict[str, Any]:
    """Decodifica y valida firma, expiración y tipo de un JWT."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "exp", "iat", "jti", "rol", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("El token ha expirado.", error_code="TOKEN_EXPIRED") from exc
    except jwt.InvalidTokenError as exc:
        raise AuthenticationError(
            "Token de autenticación inválido.", error_code="INVALID_TOKEN"
        ) from exc

    if expected_type and payload.get("type") != expected_type:
        raise AuthenticationError(
            "Tipo de token inválido para esta operación.",
            error_code="INVALID_TOKEN_TYPE",
        )
    return payload


def mask_pii(value: str | None, visible_chars: int = 2) -> str | None:
    """Enmascara datos personales identificables (CI, correo, teléfono) para logs ISO 27001."""
    if not value:
        return value
    if "@" in value:
        local, domain = value.split("@", maxsplit=1)
        masked_local = local[:visible_chars] + "***" if len(local) > visible_chars else "***"
        return f"{masked_local}@{domain}"
    if len(value) <= visible_chars * 2:
        return "*" * len(value)
    return f"{value[:visible_chars]}***{value[-visible_chars:]}"
