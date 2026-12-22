"""Pruebas unitarias Maestro-Detalle de Partes Diarias: S/M, respaldo único/HMAC y anti-BOLA."""

import struct

from app.core.enums import EstadoEstablecimientoEnum, EstadoUsuarioEnum, RolEnum
from tests.conftest import ADMIN_PASSWORD, FakeContainer


def _make_valid_png(tag: bytes = b"1") -> bytes:
    """Construye un PNG mínimo válido (magic bytes + IHDR 1x1) para pruebas en memoria."""
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00" + tag


def _make_valid_pdf(tag: bytes = b"1") -> bytes:
    return b"%PDF-1.7\n%SIDH-TEST-" + tag + b"\n%%EOF"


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
        id_tipohabitacion=1,
        nro_pieza="16",
        capacidad_maxima=4,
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


def test_parte_diaria_lote_detalles_y_resumen_diario(client, fakes: FakeContainer):
    est_id, he_id, dep_email = _setup_establecimiento_y_dependiente(fakes, sufijo="1")
    headers = _login_headers(client, dep_email)
    admin_headers = _login_headers(client, "admin@sidh.gob.bo")

    payload = {
        "id_establecimiento": est_id,
        "fecha": "2026-12-02",
        "sin_movimiento": False,
        "detalles": [
            {
                "tipo_movimiento": "LLEGO",
                "hora_movimiento": "14:00:00",
                "nombre_completo": "Camila A. Soto Tangara",
                "procedencia": "Potosi",
                "nro_ci_pasaporte": "14803151-1A",
                "edad": 20,
                "estado_civil": "SOLTERO",
                "id_habitacionestablecimiento": he_id,
                "id_nacionalidad": 1,  # Bolivia
                "id_profesion": 1,
            },
            {
                "tipo_movimiento": "LLEGO",
                "hora_movimiento": "15:10:00",
                "nombre_completo": "Mateo Gomez",
                "procedencia": "Salta, Argentina",
                "nro_ci_pasaporte": "PAS-ARG-99887766",
                "edad": 29,
                "estado_civil": "CONCUBINO",
                "id_habitacionestablecimiento": he_id,
                "id_nacionalidad": 2,  # Argentina (campo abierto)
                "id_profesion": 2,
            },
            {
                "tipo_movimiento": "SALIO",
                "hora_movimiento": "09:00:00",
                "nombre_completo": "Araceli Salome Chinche",
                "id_habitacionestablecimiento": he_id,
            },
            {
                "tipo_movimiento": "PERMANECE",
                "nombre_completo": "David J. Bravo Mendizabal",
                "id_habitacionestablecimiento": he_id,
                "id_nacionalidad": 1,
            },
        ],
    }

    resp = client.post("/api/v1/partes-diarias", headers=headers, json=payload)
    assert resp.status_code == 201
    created = resp.json()
    assert created["sin_movimiento"] is False
    assert len(created["detalles"]) == 4
    assert created["detalles"][0]["procedencia"] == "Potosí"
    assert created["detalles"][1]["procedencia"] == "Salta, Argentina"

    # No permite duplicar Parte Diaria en la misma fecha y establecimiento
    dup = client.post("/api/v1/partes-diarias", headers=headers, json=payload)
    assert dup.status_code == 409

    # Resumen diario devuelve agrupado por Llegaron, Salieron, Permanecen
    resumen = client.get(
        "/api/v1/partes-diarias/resumen-diario",
        params={"fecha": "2026-12-02", "establecimiento_id": est_id},
        headers=admin_headers,
    )
    assert resumen.status_code == 200
    data = resumen.json()
    assert len(data["llegaron"]) == 2
    assert [p["nombre_completo"] for p in data["salieron"]] == ["Araceli Salome Chinche"]
    assert [p["nombre_completo"] for p in data["permanecen"]] == ["David J. Bravo Mendizabal"]


def test_parte_diaria_sin_movimiento_sm_y_validaciones(client, fakes: FakeContainer):
    est_id, he_id, dep_email = _setup_establecimiento_y_dependiente(fakes, sufijo="SM")
    headers = _login_headers(client, dep_email)

    # S/M válido (sin detalles)
    sm_resp = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-11-30",
            "sin_movimiento": True,
            "detalles": [],
        },
    )
    assert sm_resp.status_code == 201
    assert sm_resp.json()["sin_movimiento"] is True
    assert sm_resp.json()["observaciones"] == "S/M"
    assert sm_resp.json()["detalles"] == []

    # Inválido: sin_movimiento=True pero con detalles
    bad_sm = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-12-01",
            "sin_movimiento": True,
            "detalles": [
                {
                    "tipo_movimiento": "SALIO",
                    "nombre_completo": "Juan Perez",
                    "id_habitacionestablecimiento": he_id,
                }
            ],
        },
    )
    assert bad_sm.status_code == 422

    # Inválido: sin_movimiento=False sin detalles
    bad_empty = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-12-01",
            "sin_movimiento": False,
            "detalles": [],
        },
    )
    assert bad_empty.status_code == 422

    # Inválido: boliviano con procedencia fuera de los 9 departamentos
    bad_proc = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-12-01",
            "sin_movimiento": False,
            "detalles": [
                {
                    "tipo_movimiento": "LLEGO",
                    "nombre_completo": "Pedro Mamani",
                    "procedencia": "Lima",
                    "nro_ci_pasaporte": "7273734",
                    "edad": 35,
                    "estado_civil": "CASADO",
                    "id_habitacionestablecimiento": he_id,
                    "id_nacionalidad": 1,
                    "id_profesion": 1,
                }
            ],
        },
    )
    assert bad_proc.status_code == 422


def test_respaldo_unicidad_magic_bytes_e_integridad_hmac(client, fakes: FakeContainer):
    est_id, _, dep_email = _setup_establecimiento_y_dependiente(fakes, sufijo="R")
    headers = _login_headers(client, dep_email)
    admin_headers = _login_headers(client, "admin@sidh.gob.bo")

    p1 = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={"id_establecimiento": est_id, "fecha": "2026-11-30", "sin_movimiento": True},
    ).json()
    p2 = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={"id_establecimiento": est_id, "fecha": "2026-12-01", "sin_movimiento": True},
    ).json()

    # 1. Archivo falsificado (.jpg pero contenido de texto plano) -> 422
    spoof = client.post(
        f"/api/v1/partes-diarias/{p1['id']}/respaldo",
        headers=headers,
        files={"file": ("falso.jpg", b"esto no es una imagen jpeg real", "image/jpeg")},
    )
    assert spoof.status_code == 422

    # 2. Subida válida de PNG con metadatos IHDR y sello HMAC
    png_bytes = _make_valid_png(b"dia1")
    up1 = client.post(
        f"/api/v1/partes-diarias/{p1['id']}/respaldo",
        headers=headers,
        files={"file": ("parte_30_nov.png", png_bytes, "image/png")},
    )
    assert up1.status_code == 200
    body1 = up1.json()
    assert body1["respaldo_mime_type"] == "image/png"
    assert len(body1["respaldo_sha256"]) == 64
    assert len(body1["respaldo_hmac"]) == 64
    assert body1["respaldo_metadatos"]["ancho_px"] == 1

    # 3. Intentar reutilizar el MISMO archivo en otra Parte Diaria -> 409 Conflict (duplicado)
    dup_file = client.post(
        f"/api/v1/partes-diarias/{p2['id']}/respaldo",
        headers=headers,
        files={"file": ("copia_renombrada.png", png_bytes, "image/png")},
    )
    assert dup_file.status_code == 409

    # 4. Subir PDF válido en p2 -> 200 OK
    pdf_bytes = _make_valid_pdf(b"dia2")
    up2 = client.post(
        f"/api/v1/partes-diarias/{p2['id']}/respaldo",
        headers=headers,
        files={"file": ("parte_01_dic.pdf", pdf_bytes, "application/pdf")},
    )
    assert up2.status_code == 200
    assert up2.json()["respaldo_mime_type"] == "application/pdf"

    # 5. Admin puede visualizar/descargar el archivo físico de respaldo (GET /{id}/respaldo)
    get_file = client.get(
        f"/api/v1/partes-diarias/{p1['id']}/respaldo",
        headers=admin_headers,
    )
    assert get_file.status_code == 200
    assert get_file.headers["content-type"] == "image/png"
    assert get_file.headers["x-respaldo-sha256"] == body1["respaldo_sha256"]
    assert get_file.content == png_bytes

    # 6. Verificación de integridad (integro=True)
    ver_ok = client.get(
        f"/api/v1/partes-diarias/{p1['id']}/verificar-respaldo",
        headers=admin_headers,
    )
    assert ver_ok.status_code == 200
    assert ver_ok.json()["integro"] is True
    assert ver_ok.json()["motivos"] == []

    # 6. Simular alteración del archivo almacenado -> verificación detecta manipulación
    storage_key = body1["respaldo"]
    fakes.storage.files[storage_key] = png_bytes + b"ALTERADO"
    ver_tampered = client.get(
        f"/api/v1/partes-diarias/{p1['id']}/verificar-respaldo",
        headers=admin_headers,
    )
    assert ver_tampered.status_code == 200
    assert ver_tampered.json()["integro"] is False
    assert len(ver_tampered.json()["motivos"]) >= 2


def test_anti_bola_prevents_cross_establishment_access(client, fakes: FakeContainer):
    est1_id, he1_id, dep1_email = _setup_establecimiento_y_dependiente(fakes, sufijo="A")
    est2_id, he2_id, dep2_email = _setup_establecimiento_y_dependiente(fakes, sufijo="B")

    h_dep1 = _login_headers(client, dep1_email)
    h_dep2 = _login_headers(client, dep2_email)

    # Dep1 intenta cargar Parte Diaria para establecimiento 2 -> 403
    forbidden_est = client.post(
        "/api/v1/partes-diarias",
        headers=h_dep1,
        json={"id_establecimiento": est2_id, "fecha": "2026-12-02", "sin_movimiento": True},
    )
    assert forbidden_est.status_code == 403

    # Dep1 intenta usar habitación del establecimiento 2 dentro de su propio establecimiento -> 403
    forbidden_hab = client.post(
        "/api/v1/partes-diarias",
        headers=h_dep1,
        json={
            "id_establecimiento": est1_id,
            "fecha": "2026-12-02",
            "sin_movimiento": False,
            "detalles": [
                {
                    "tipo_movimiento": "PERMANECE",
                    "nombre_completo": "Intruso Test",
                    "id_habitacionestablecimiento": he2_id,
                    "id_nacionalidad": 1,
                }
            ],
        },
    )
    assert forbidden_hab.status_code == 403

    # Dep1 registra en su establecimiento y Dep2 no puede consultarlo
    ok = client.post(
        "/api/v1/partes-diarias",
        headers=h_dep1,
        json={
            "id_establecimiento": est1_id,
            "fecha": "2026-12-02",
            "sin_movimiento": False,
            "detalles": [
                {
                    "tipo_movimiento": "PERMANECE",
                    "nombre_completo": "Huesped Valido",
                    "id_habitacionestablecimiento": he1_id,
                    "id_nacionalidad": 1,
                }
            ],
        },
    )
    assert ok.status_code == 201

    cross_read = client.get(f"/api/v1/partes-diarias?establecimiento_id={est1_id}", headers=h_dep2)
    assert cross_read.status_code == 403


def test_capacidad_maxima_ocupacion_automatica_y_previsualizacion_salidas(
    client, fakes: FakeContainer
):
    est_id, he1_id, dep_email = _setup_establecimiento_y_dependiente(fakes, sufijo="CAP")
    he2 = fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est_id,
        id_tipohabitacion=1,
        nro_pieza="101",
        capacidad_maxima=1,
    )
    headers = _login_headers(client, dep_email)

    # 1. Intentar meter 2 huéspedes en pieza 101 (capacidad_maxima=1) -> 422
    over_cap = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-12-01",
            "sin_movimiento": False,
            "detalles": [
                {
                    "tipo_movimiento": "LLEGO",
                    "nombre_completo": "Huesped Uno",
                    "nro_ci_pasaporte": "1111111",
                    "edad": 25,
                    "estado_civil": "SOLTERO",
                    "id_habitacionestablecimiento": he2.id,
                    "id_nacionalidad": 1,
                    "id_profesion": 1,
                },
                {
                    "tipo_movimiento": "LLEGO",
                    "nombre_completo": "Huesped Dos",
                    "nro_ci_pasaporte": "2222222",
                    "edad": 26,
                    "estado_civil": "SOLTERO",
                    "id_habitacionestablecimiento": he2.id,
                    "id_nacionalidad": 1,
                    "id_profesion": 1,
                },
            ],
        },
    )
    assert over_cap.status_code == 422
    assert over_cap.json()["error"] == "BUSINESS_RULE_VIOLATION"

    # 2. Día 1: llegan 1 huésped a he1 (pieza 16) y 1 huésped a he2 (pieza 101)
    d1 = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-12-01",
            "sin_movimiento": False,
            "detalles": [
                {
                    "tipo_movimiento": "LLEGO",
                    "nombre_completo": "Carlos Quispe",
                    "nro_ci_pasaporte": "3333333",
                    "edad": 30,
                    "estado_civil": "CASADO",
                    "id_habitacionestablecimiento": he1_id,
                    "id_nacionalidad": 1,
                    "id_profesion": 1,
                },
                {
                    "tipo_movimiento": "LLEGO",
                    "nombre_completo": "Maria Flores",
                    "nro_ci_pasaporte": "4444444",
                    "edad": 28,
                    "estado_civil": "SOLTERO",
                    "id_habitacionestablecimiento": he2.id,
                    "id_nacionalidad": 1,
                    "id_profesion": 1,
                },
            ],
        },
    )
    assert d1.status_code == 201

    # Ambas habitaciones pasaron automáticamente a OCUPADA
    estado = client.get(f"/api/v1/partes-diarias/estado-habitaciones/{est_id}", headers=headers)
    assert estado.status_code == 200
    assert len(estado.json()["habitaciones_ocupadas"]) == 2
    assert len(estado.json()["habitaciones_libres"]) == 0

    # 3. Día 2: previsualizar salida de Maria Flores (pieza 101)
    prev = client.post(
        f"/api/v1/partes-diarias/previsualizar-movimientos/{est_id}",
        headers=headers,
        json={
            "salidas": [
                {
                    "id_habitacionestablecimiento": he2.id,
                    "nombre_completo": "Maria Flores",
                }
            ]
        },
    )
    assert prev.status_code == 200
    pdata = prev.json()
    assert len(pdata["habitaciones_ocupadas"]) == 2
    assert [h["nro_pieza"] for h in pdata["habitaciones_con_permanencia"]] == ["16"]
    assert [h["nro_pieza"] for h in pdata["habitaciones_que_quedan_libres"]] == ["101"]
    assert [p["nombre_completo"] for p in pdata["permanecen_sugeridos"]] == ["Carlos Quispe"]

    # 4. Guardar Día 2 solo enviando SALIO + autocompletar_permanecen=True
    d2 = client.post(
        "/api/v1/partes-diarias",
        headers=headers,
        json={
            "id_establecimiento": est_id,
            "fecha": "2026-12-02",
            "sin_movimiento": False,
            "autocompletar_permanecen": True,
            "detalles": [
                {
                    "tipo_movimiento": "SALIO",
                    "hora_movimiento": "10:00:00",
                    "nombre_completo": "Maria Flores",
                    "id_habitacionestablecimiento": he2.id,
                }
            ],
        },
    )
    assert d2.status_code == 201
    tipos = [(d["tipo_movimiento"], d["nombre_completo"]) for d in d2.json()["detalles"]]
    assert ("SALIO", "Maria Flores") in tipos
    assert ("PERMANECE", "Carlos Quispe") in tipos

    # Verificar que pieza 101 pasó automáticamente a LIBRE y pieza 16 sigue OCUPADA
    estado2 = client.get(f"/api/v1/partes-diarias/estado-habitaciones/{est_id}", headers=headers)
    assert [h["nro_pieza"] for h in estado2.json()["habitaciones_ocupadas"]] == ["16"]
    assert [h["nro_pieza"] for h in estado2.json()["habitaciones_libres"]] == ["101"]
