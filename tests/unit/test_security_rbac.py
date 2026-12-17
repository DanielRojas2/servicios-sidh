"""Pruebas unitarias de seguridad: JWT, revocación, bloqueo, OWASP headers y RBAC."""

from unittest.mock import MagicMock

import pytest

from app.core.enums import EstadoUsuarioEnum, RolEnum
from app.core.exceptions import AccountLockedError, AuthenticationError, BusinessRuleError
from app.core.security import mask_pii, validate_password_policy
from app.modules.auth.service import AuthService
from tests.conftest import ADMIN_PASSWORD, FakeContainer


def test_security_headers_present_on_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "Strict-Transport-Security" in resp.headers
    assert "X-Request-ID" in resp.headers


def test_password_policy_pisi_rejects_weak_passwords():
    with pytest.raises(BusinessRuleError):
        validate_password_policy("corta1A!")
    with pytest.raises(BusinessRuleError):
        validate_password_policy("sinmayusculas1!")
    with pytest.raises(BusinessRuleError):
        validate_password_policy("SinEspeciales123")
    validate_password_policy("ClaveValida#2026")


def test_mask_pii_hides_sensitive_values():
    assert mask_pii("juan.perez@sidh.gob.bo") == "ju***@sidh.gob.bo"
    assert mask_pii("12345678") == "12***78"
    assert mask_pii(None) is None


def test_login_logout_refresh_and_revocation(client):
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"correo": "admin@sidh.gob.bo", "password": ADMIN_PASSWORD},
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    me_resp = client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["rol"] == "ADMIN"

    # Refresh token rotation
    ref_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert ref_resp.status_code == 200
    # Reusar el refresh token viejo debe fallar
    reuse_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": tokens["refresh_token"]},
    )
    assert reuse_resp.status_code == 401

    # Logout revoca el access token
    logout_resp = client.post("/api/v1/auth/logout", headers=headers, json={})
    assert logout_resp.status_code == 204

    after_logout = client.get("/api/v1/auth/me", headers=headers)
    assert after_logout.status_code == 401


def test_brute_force_lockout_with_mocked_audit(fakes: FakeContainer):
    mock_audit = MagicMock()
    service = AuthService(auth_repo=fakes.auth, audit_repo=mock_audit)

    for _ in range(5):
        with pytest.raises(AuthenticationError):
            service.login(correo="admin@sidh.gob.bo", password="WrongPassword#123")

    with pytest.raises(AccountLockedError):
        service.login(correo="admin@sidh.gob.bo", password=ADMIN_PASSWORD)

    assert mock_audit.registrar.call_count == 5


def test_anti_bopla_rejects_extra_fields(client):
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "correo": "admin@sidh.gob.bo",
            "password": ADMIN_PASSWORD,
            "rol": "ADMIN",  # Campo no permitido (BOPLA)
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"] == "VALIDATION_ERROR"


def test_rbac_blocks_non_admin_from_solicitudes_list(fakes: FakeContainer, client):
    gerente_user = fakes.auth.create_usuario(
        correo="gerente@hotel.bo",
        password_hash=fakes.auth.get_by_correo("admin@sidh.gob.bo").password_hash,
        rol=RolEnum.GERENTE_PROPIETARIO,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    assert gerente_user.id > 0
    login = client.post(
        "/api/v1/auth/login",
        json={"correo": "gerente@hotel.bo", "password": ADMIN_PASSWORD},
    ).json()
    resp = client.get(
        "/api/v1/solicitudes",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    )
    assert resp.status_code == 403
