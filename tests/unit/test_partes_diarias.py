"""Pruebas unitarias de Partes Diarias: procedencia, anti-BOLA, salidas y resumen diario."""

from datetime import date

from app.core.enums import EstadoEstablecimientoEnum, EstadoUsuarioEnum, RolEnum
from tests.conftest import ADMIN_PASSWORD, FakeContainer


def _setup_establecimiento_y_dependiente(
    fakes: FakeContainer, *, sufijo: str
) -> tuple[int, int, str]:
    pw_hash = fakes.auth.get_by_correo("admin@sidh.gob.bo").password_hash
    u_ger = fakes.auth.create_usuario(
        correo=f"gerente.{sufijo}@sidh.bo",
        password_hash=pw_hash,
        rol=RolEnum.GERENTE_PROPIETARIO,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    ger = fakes.establecimientos.create_gerente(
        id_usuario=u_ger.id,
        nombres="Carlos",
        ap_paterno=f"Perez{sufijo}",
        ap_materno="Lopez",
        ci=f"50000{sufijo}",
        celular="72400001",
        correo=u_ger.correo,
    )
    est = fakes.establecimientos.create_establecimiento(
        nombre=f"ALOJAMIENTO {sufijo}",
        direccion="Calle Velasco Galvarro 6278",
        coordenadas="-17.97,-67.11",
        contacto="25274079",
        id_categoria=6,  # A
        id_tipoestablecimiento=5,  # Alojamiento
        id_gerentepropietario=ger.id,
        estado=EstadoEstablecimientoEnum.APROBADO,
    )
    he = fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est.id,
        id_habitacion=1,
        nro_pieza="16",
        descripcion="Pieza 16",
    )
    u_dep = fakes.auth.create_usuario(
        correo=f"dep.{sufijo}@sidh.bo",
        password_hash=pw_hash,
        rol=RolEnum.DEPENDIENTE,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    fakes.dependientes.create_dependiente(
        id_usuario=u_dep.id,
        nombres="Lucia",
        ap_paterno=f"Soto{sufijo}",
        ap_materno="Tangara",
        ci=f"60000{sufijo}",
        celular="72400002",
        correo=u_dep.correo,
        id_establecimiento=est.id,
    )
    return est.id, he.id, u_dep.correo


def _login_headers(client, correo: str) -> dict[str, str]:
    tok = client.post(
        "/api/v1/auth/login",
        json={"correo": correo, "password": ADMIN_PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_procedencia_bolivia_enum_and_extranjero_open_or_null(client, fakes: FakeContainer):
    _, he_id, dep_email = _setup_establecimiento_y_dependiente(fakes, sufijo="1")
    headers = _login_headers(client, dep_email)

    # 1. Boliviano con departamento válido del ENUM (normaliza tildes)
    r1 = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Camila A. Soto Tangara",
            "procedencia": "Potosi",
            "nro_ci_pasaporte": "14803151-1A",
            "edad": 20,
            "estado_civil": "SOLTERO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 1,  # Bolivia (BOL)
            "id_profesion": 1,
        },
    )
    assert r1.status_code == 201
    assert r1.json()["procedencia"] == "Potosí"
    assert r1.json()["nro_ci_pasaporte"] == "14803151-1A"

    # 2. Boliviano con procedencia inválida fuera de los 9 departamentos -> 422
    r_bad = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Juan Perez",
            "procedencia": "Buenos Aires",
            "nro_ci_pasaporte": "7273734",
            "edad": 37,
            "estado_civil": "CASADO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 1,  # Bolivia
            "id_profesion": 1,
        },
    )
    assert r_bad.status_code == 422

    # 3. Boliviano dejando procedencia vacía (opcional permitido) -> 201
    r_bol_null = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Maria Quispe",
            "procedencia": None,
            "nro_ci_pasaporte": "7268039",
            "edad": 36,
            "estado_civil": "DIVORCIADO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 1,
            "id_profesion": 1,
        },
    )
    assert r_bol_null.status_code == 201
    assert r_bol_null.json()["procedencia"] is None

    # 4. Extranjero con campo abierto libre -> 201
    r_ext_open = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Mateo Gomez",
            "procedencia": "Salta, Argentina",
            "nro_ci_pasaporte": "PAS-ARG-99887766",
            "edad": 29,
            "estado_civil": "CONCUBINO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 2,  # Argentina
            "id_profesion": 2,
        },
    )
    assert r_ext_open.status_code == 201
    assert r_ext_open.json()["procedencia"] == "Salta, Argentina"

    # 5. Extranjero sin procedencia (NULL) -> 201
    r_ext_null = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Elena Torres",
            "nro_ci_pasaporte": "PE1234567890",
            "edad": 41,
            "estado_civil": "VIUDO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 3,  # Perú
            "id_profesion": 2,
        },
    )
    assert r_ext_null.status_code == 201
    assert r_ext_null.json()["procedencia"] is None


def test_anti_bola_prevents_cross_establishment_access(client, fakes: FakeContainer):
    est1_id, he1_id, dep1_email = _setup_establecimiento_y_dependiente(fakes, sufijo="A")
    _, he2_id, dep2_email = _setup_establecimiento_y_dependiente(fakes, sufijo="B")

    h_dep1 = _login_headers(client, dep1_email)
    h_dep2 = _login_headers(client, dep2_email)

    # Dep1 intenta registrar en habitación del establecimiento 2 -> 403
    forbidden = client.post(
        "/api/v1/partes-diarias",
        headers=h_dep1,
        json={
            "nombre_completo": "Intruso Test",
            "procedencia": "Oruro",
            "nro_ci_pasaporte": "9988776",
            "edad": 25,
            "estado_civil": "SOLTERO",
            "id_habitacionestablecimiento": he2_id,
            "id_nacionalidad": 1,
            "id_profesion": 1,
        },
    )
    assert forbidden.status_code == 403

    # Dep1 registra en su establecimiento y Dep2 no puede consultar establecimiento 1
    ok = client.post(
        "/api/v1/partes-diarias",
        headers=h_dep1,
        json={
            "nombre_completo": "Huesped Valido",
            "procedencia": "Oruro",
            "nro_ci_pasaporte": "1122334",
            "edad": 30,
            "estado_civil": "SOLTERO",
            "id_habitacionestablecimiento": he1_id,
            "id_nacionalidad": 1,
            "id_profesion": 1,
        },
    )
    assert ok.status_code == 201

    cross_read = client.get(f"/api/v1/partes-diarias?establecimiento_id={est1_id}", headers=h_dep2)
    assert cross_read.status_code == 403


def test_resumen_diario_llegaron_salieron_permanecen(client, fakes: FakeContainer):
    est_id, he_id, dep_email = _setup_establecimiento_y_dependiente(fakes, sufijo="R")
    headers = _login_headers(client, dep_email)
    admin_headers = _login_headers(client, "admin@sidh.gob.bo")

    # Huésped 1 llegó el 1 de dic y sigue permaneciendo el 2 de dic
    client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "David J. Bravo",
            "procedencia": "La Paz",
            "nro_ci_pasaporte": "1111111",
            "edad": 40,
            "estado_civil": "CASADO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 1,
            "id_profesion": 2,
            "fecha_ingreso": "2026-12-01",
            "hora_ingreso": "10:00:00",
        },
    )

    # Huésped 2 llegó el 1 de dic y salió el 2 de dic
    p2 = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Araceli Chinche",
            "procedencia": "Oruro",
            "nro_ci_pasaporte": "2222222",
            "edad": 28,
            "estado_civil": "SOLTERO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 1,
            "id_profesion": 1,
            "fecha_ingreso": "2026-12-01",
            "hora_ingreso": "11:00:00",
        },
    ).json()
    sal = client.patch(
        f"/api/v1/partes-diarias/{p2['id']}/salida",
        headers=headers,
        json={"fecha_salida": "2026-12-02", "hora_salida": "09:00:00"},
    )
    assert sal.status_code == 200

    # Huésped 3 llegó el 2 de dic
    client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "nombre_completo": "Yubinka Menacho",
            "procedencia": "Beni",
            "nro_ci_pasaporte": "13318747",
            "edad": 23,
            "estado_civil": "SOLTERO",
            "id_habitacionestablecimiento": he_id,
            "id_nacionalidad": 1,
            "id_profesion": 1,
            "fecha_ingreso": "2026-12-02",
            "hora_ingreso": "14:00:00",
        },
    )

    # Admin consulta el resumen diario del 2 de diciembre
    resumen = client.get(
        "/api/v1/partes-diarias/resumen-diario",
        params={"fecha": str(date(2026, 12, 2)), "establecimiento_id": est_id},
        headers=admin_headers,
    )
    assert resumen.status_code == 200
    data = resumen.json()
    assert [p["nombre_completo"] for p in data["llegaron"]] == ["Yubinka Menacho"]
    assert [p["nombre_completo"] for p in data["salieron"]] == ["Araceli Chinche"]
    assert [p["nombre_completo"] for p in data["permanecen"]] == ["David J. Bravo"]
