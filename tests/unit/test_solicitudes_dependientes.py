"""Pruebas unitarias del flujo de solicitud de Gerente, aprobación Admin y Dependientes."""

from tests.conftest import ADMIN_PASSWORD


def _solicitud_payload(
    *,
    correo: str = "luis.morales@hotel.bo",
    ci: str = "3456789",
    nombre_est: str = "TORRE SUCRE HOTEL",
    id_categoria: int = 1,
    id_tipo: int = 1,
) -> dict:
    return {
        "gerente": {
            "nombres": "Luis",
            "ap_paterno": "Morales",
            "ap_materno": "Velez",
            "ci": ci,
            "celular": "75423974",
            "correo": correo,
            "password": "Gerente#2026!Secure",
        },
        "establecimiento": {
            "nombre": nombre_est,
            "direccion": "Calle Sucre N 517 Esquina 6 de Octubre",
            "coordenadas": "-17.9698,-67.1145",
            "contacto": "25276320",
            "id_categoria": id_categoria,
            "id_tipoestablecimiento": id_tipo,
        },
    }


def test_solicitud_rejects_categoria_a_for_hotel(client):
    resp = client.post(
        "/api/v1/solicitudes/registro",
        json=_solicitud_payload(id_categoria=6, id_tipo=1),  # A en Hotel
    )
    assert resp.status_code == 422
    assert resp.json()["error"] == "BUSINESS_RULE_VIOLATION"


def test_full_onboarding_approval_and_dependiente_creation(client):
    # 1. Gerente solicita acceso (queda PENDIENTE)
    reg = client.post("/api/v1/solicitudes/registro", json=_solicitud_payload())
    assert reg.status_code == 201
    est_id = reg.json()["establecimiento"]["id"]
    assert reg.json()["establecimiento"]["estado"] == "PENDIENTE"

    # 2. Mientras está PENDIENTE no puede iniciar sesión
    login_pend = client.post(
        "/api/v1/auth/login",
        json={"correo": "luis.morales@hotel.bo", "password": "Gerente#2026!Secure"},
    )
    assert login_pend.status_code == 403

    # 3. Admin inicia sesión y aprueba la solicitud
    admin_tokens = client.post(
        "/api/v1/auth/login",
        json={"correo": "admin@sidh.gob.bo", "password": ADMIN_PASSWORD},
    ).json()
    admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}

    pendientes = client.get("/api/v1/solicitudes", headers=admin_headers)
    assert pendientes.status_code == 200
    assert len(pendientes.json()) == 1
    assert pendientes.json()[0]["gerente"]["nombres"] == "Luis"
    assert pendientes.json()[0]["gerente"]["ci"] == "3456789"
    assert pendientes.json()[0]["gerente"]["correo"] == "luis.morales@hotel.bo"

    aprobar = client.post(
        f"/api/v1/solicitudes/{est_id}/aprobar",
        headers=admin_headers,
        json={"observacion": "Documentación verificada."},
    )
    assert aprobar.status_code == 200
    assert aprobar.json()["estado"] == "APROBADO"

    # Admin consulta establecimientos y recibe el objeto gerente completo
    lista_est = client.get("/api/v1/establecimientos", headers=admin_headers)
    assert lista_est.status_code == 200
    est_item = lista_est.json()[0]
    assert est_item["gerente"]["nombres"] == "Luis"
    assert est_item["gerente"]["ap_paterno"] == "Morales"
    assert est_item["gerente"]["ap_materno"] == "Velez"
    assert est_item["gerente"]["celular"] == "75423974"
    assert est_item["gerente"]["correo"] == "luis.morales@hotel.bo"

    # 4. Ahora el Gerente inicia sesión y habilita un Dependiente
    gerente_tokens = client.post(
        "/api/v1/auth/login",
        json={"correo": "luis.morales@hotel.bo", "password": "Gerente#2026!Secure"},
    ).json()
    gerente_headers = {"Authorization": f"Bearer {gerente_tokens['access_token']}"}

    dep_resp = client.post(
        "/api/v1/dependientes",
        headers=gerente_headers,
        json={
            "nombres": "Ana",
            "ap_paterno": "Quispe",
            "ap_materno": "Mamani",
            "ci": "7891234",
            "celular": "72300038",
            "correo": "ana.recepcion@hotel.bo",
            "password": "Dependiente#2026!",
            "id_establecimiento": est_id,
        },
    )
    assert dep_resp.status_code == 201
    assert dep_resp.json()["id_establecimiento"] == est_id

    # 5. El Dependiente puede iniciar sesión inmediatamente
    dep_login = client.post(
        "/api/v1/auth/login",
        json={"correo": "ana.recepcion@hotel.bo", "password": "Dependiente#2026!"},
    )
    assert dep_login.status_code == 200
