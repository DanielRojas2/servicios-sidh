"""Pruebas de borrador colaborativo (2 dependientes), caché TTL y ventana 06:00-11:59."""

import struct
from datetime import date, datetime

import pytest

from app.core.config import get_settings
from app.core.enums import EstadoEstablecimientoEnum, EstadoUsuarioEnum, RolEnum
from app.modules.partes_diarias.service import (
    PartesDiariasService,
    calcular_fecha_jornada,
    calcular_ventana_jornada,
)
from tests.conftest import ADMIN_PASSWORD, FakeContainer


def _make_png(tag: bytes) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00" + tag


def _setup_est_con_dos_dependientes(fakes: FakeContainer) -> tuple[int, int, int, str, str]:
    pw_hash = fakes.auth.get_by_correo("admin@sidh.gob.bo").password_hash
    u_ger = fakes.auth.create_usuario(
        correo="gerente.turnos@hotel.bo",
        password_hash=pw_hash,
        rol=RolEnum.GERENTE_PROPIETARIO,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    ger = fakes.establecimientos.create_gerente(
        id_usuario=u_ger.id,
        nombres="Luis",
        ap_paterno="Morales",
        ap_materno="Velez",
        ci="800001",
        celular="75423974",
        correo=u_ger.correo,
    )
    est = fakes.establecimientos.create_establecimiento(
        nombre="HOTEL TURNOS",
        direccion="Calle Bolívar 100",
        coordenadas="-17.96,-67.11",
        contacto="25210672",
        id_categoria=1,
        id_tipoestablecimiento=1,
        id_gerentepropietario=ger.id,
        estado=EstadoEstablecimientoEnum.APROBADO,
    )
    h1 = fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est.id, id_tipohabitacion=1, nro_pieza="101", capacidad_maxima=2
    )
    h2 = fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est.id, id_tipohabitacion=1, nro_pieza="102", capacidad_maxima=2
    )

    u_dep1 = fakes.auth.create_usuario(
        correo="turno.manana@hotel.bo",
        password_hash=pw_hash,
        rol=RolEnum.DEPENDIENTE,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    fakes.dependientes.create_dependiente(
        id_usuario=u_dep1.id,
        nombres="Turno",
        ap_paterno="Manana",
        ap_materno="Uno",
        ci="800002",
        celular="72300001",
        correo=u_dep1.correo,
        id_establecimiento=est.id,
    )

    u_dep2 = fakes.auth.create_usuario(
        correo="turno.noche@hotel.bo",
        password_hash=pw_hash,
        rol=RolEnum.DEPENDIENTE,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    fakes.dependientes.create_dependiente(
        id_usuario=u_dep2.id,
        nombres="Turno",
        ap_paterno="Noche",
        ap_materno="Dos",
        ci="800003",
        celular="72300002",
        correo=u_dep2.correo,
        id_establecimiento=est.id,
    )
    return est.id, h1.id, h2.id, u_dep1.correo, u_dep2.correo


def _headers(client, correo: str) -> dict[str, str]:
    tok = client.post(
        "/api/v1/auth/login",
        json={"correo": correo, "password": ADMIN_PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_ventana_horaria_06am_a_06am_y_plazo_1159am():
    tz = get_settings().tz
    # 03:30 AM del 22 de diciembre sigue perteneciendo a la jornada del 21 de diciembre
    assert calcular_fecha_jornada(datetime(2026, 12, 22, 3, 30, tzinfo=tz)) == date(2026, 12, 21)
    # 06:00 AM del 22 de diciembre abre la jornada del 22 de diciembre
    assert calcular_fecha_jornada(datetime(2026, 12, 22, 6, 0, tzinfo=tz)) == date(2026, 12, 22)

    inicio, fin, plazo = calcular_ventana_jornada(date(2026, 12, 21))
    assert inicio == datetime(2026, 12, 21, 6, 0, 0, tzinfo=tz)
    assert fin == datetime(2026, 12, 22, 6, 0, 0, tzinfo=tz)
    assert plazo == datetime(2026, 12, 22, 11, 59, 59, tzinfo=tz)


def test_dos_dependientes_colaboran_con_cache_concurrencia_y_plazo(
    client, fakes: FakeContainer, monkeypatch: pytest.MonkeyPatch
):
    tz = get_settings().tz
    # Simulamos las 10:00 AM del 21 de diciembre
    monkeypatch.setattr(
        PartesDiariasService,
        "_now_bo",
        staticmethod(lambda: datetime(2026, 12, 21, 10, 0, 0, tzinfo=tz)),
    )

    est_id, h1_id, h2_id, dep1_email, dep2_email = _setup_est_con_dos_dependientes(fakes)
    h_dep1 = _headers(client, dep1_email)
    h_dep2 = _headers(client, dep2_email)

    # 1. Dependiente 1 (turno mañana) carga un huésped en el borrador
    r1 = client.post(
        f"/api/v1/partes-diarias/borrador/{est_id}/movimientos",
        headers=h_dep1,
        json={
            "tipo_movimiento": "LLEGO",
            "nombre_completo": "Huesped Manana",
            "procedencia": "Oruro",
            "nro_ci_pasaporte": "1001001",
            "edad": 30,
            "estado_civil": "SOLTERO",
            "id_habitacionestablecimiento": h1_id,
            "id_nacionalidad": 1,
            "id_profesion": 1,
        },
    )
    assert r1.status_code == 201
    assert r1.json()["estado"] == "BORRADOR"
    assert r1.json()["version"] == 1
    parte_id = r1.json()["id"]

    # 2. Dependiente 2 (turno noche, 02:00 AM del 22 dic -> sigue en jornada 2026-12-21)
    monkeypatch.setattr(
        PartesDiariasService,
        "_now_bo",
        staticmethod(lambda: datetime(2026, 12, 22, 2, 0, 0, tzinfo=tz)),
    )
    b_miss = client.get(f"/api/v1/partes-diarias/borrador/{est_id}", headers=h_dep2)
    assert b_miss.status_code == 200
    assert b_miss.json()["fecha_jornada"] == "2026-12-21"
    assert b_miss.json()["desde_cache"] is False
    assert len(b_miss.json()["parte_diaria"]["detalles"]) == 1

    # Segunda lectura inmediata sirve desde caché
    b_hit = client.get(f"/api/v1/partes-diarias/borrador/{est_id}", headers=h_dep2)
    assert b_hit.status_code == 200
    assert b_hit.json()["desde_cache"] is True

    # Dependiente 2 agrega otro huésped sin perder el de Dependiente 1
    r2 = client.post(
        f"/api/v1/partes-diarias/borrador/{est_id}/movimientos",
        headers=h_dep2,
        json={
            "tipo_movimiento": "LLEGO",
            "nombre_completo": "Huesped Noche",
            "procedencia": "La Paz",
            "nro_ci_pasaporte": "2002002",
            "edad": 25,
            "estado_civil": "CASADO",
            "id_habitacionestablecimiento": h2_id,
            "id_nacionalidad": 1,
            "id_profesion": 2,
        },
    )
    assert r2.status_code == 201
    assert r2.json()["version"] == 2
    assert len(r2.json()["detalles"]) == 2
    assert r2.json()["detalles"][0]["registrado_por"] != r2.json()["detalles"][1]["registrado_por"]

    # 3. Concurrencia optimista: version_esperada=1 (obsoleta) -> 409 VERSION_CONFLICT
    conflict = client.patch(
        f"/api/v1/partes-diarias/borrador/{est_id}",
        headers=h_dep1,
        json={"observaciones": "Nota turno mañana", "version_esperada": 1},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"] == "VERSION_CONFLICT"

    # 4. A las 11:30 AM del día siguiente (22 dic), se sube respaldo y se envía definitivamente
    monkeypatch.setattr(
        PartesDiariasService,
        "_now_bo",
        staticmethod(lambda: datetime(2026, 12, 22, 11, 30, 0, tzinfo=tz)),
    )
    up = client.post(
        f"/api/v1/partes-diarias/{parte_id}/respaldo",
        headers=h_dep1,
        files={"file": ("parte_21_dic.png", _make_png(b"21dic"), "image/png")},
    )
    assert up.status_code == 200

    envio = client.post(
        f"/api/v1/partes-diarias/borrador/{est_id}/enviar",
        headers=h_dep1,
        json={"fecha": "2026-12-21", "requerir_respaldo": True},
    )
    assert envio.status_code == 200
    assert envio.json()["estado"] == "ENVIADA"
    assert envio.json()["enviada_en"] is not None

    # Una vez ENVIADA, ya no se pueden agregar movimientos -> 409
    after_send = client.post(
        f"/api/v1/partes-diarias/borrador/{est_id}/movimientos",
        params={"fecha": "2026-12-21"},
        headers=h_dep2,
        json={
            "tipo_movimiento": "SALIO",
            "nombre_completo": "Huesped Manana",
            "id_habitacionestablecimiento": h1_id,
        },
    )
    assert after_send.status_code == 409


def test_plazo_vencido_despues_de_12pm_del_dia_siguiente(
    client, fakes: FakeContainer, monkeypatch: pytest.MonkeyPatch
):
    tz = get_settings().tz
    est_id, h1_id, _, dep1_email, _ = _setup_est_con_dos_dependientes(fakes)
    h_dep1 = _headers(client, dep1_email)

    # 12:00:01 PM del 22 de diciembre -> plazo vencido para la jornada del 21 de diciembre
    monkeypatch.setattr(
        PartesDiariasService,
        "_now_bo",
        staticmethod(lambda: datetime(2026, 12, 22, 12, 0, 1, tzinfo=tz)),
    )
    resp = client.post(
        f"/api/v1/partes-diarias/borrador/{est_id}/movimientos",
        params={"fecha": "2026-12-21"},
        headers=h_dep1,
        json={
            "tipo_movimiento": "SALIO",
            "nombre_completo": "Tarde",
            "id_habitacionestablecimiento": h1_id,
        },
    )
    assert resp.status_code == 422
    assert resp.json()["error"] == "PLAZO_VENCIDO"
