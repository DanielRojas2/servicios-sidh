"""Pruebas unitarias de Estadísticas Hoteleras: cálculo automático, plazo día 5 y respaldo."""

import struct
from datetime import date, datetime

import pytest

from app.core.config import get_settings
from app.core.enums import (
    EstadoCivilEnum,
    EstadoEstablecimientoEnum,
    EstadoParteDiariaEnum,
    EstadoUsuarioEnum,
    RolEnum,
    TipoMovimientoEnum,
)
from app.modules.estadisticas_hoteleras.service import (
    EstadisticasHotelerasService,
    calcular_plazo_entrega_estadistica,
)
from tests.conftest import ADMIN_PASSWORD, FakeContainer


def _make_png(tag: bytes) -> bytes:
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + ihdr + b"\x00\x00\x00\x00" + tag


def _setup_establecimiento_con_movimientos_agosto(fakes: FakeContainer) -> tuple[int, str]:
    pw_hash = fakes.auth.get_by_correo("admin@sidh.gob.bo").password_hash
    u_ger = fakes.auth.create_usuario(
        correo="ger.imperio@hotel.bo",
        password_hash=pw_hash,
        rol=RolEnum.GERENTE_PROPIETARIO,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    ger = fakes.establecimientos.create_gerente(
        id_usuario=u_ger.id,
        nombres="Carlos",
        ap_paterno="Vargas",
        ap_materno="Lopez",
        ci="900001",
        celular="72400099",
        correo=u_ger.correo,
    )
    est = fakes.establecimientos.create_establecimiento(
        nombre="EL IMPERIO DE CARLOS V",
        direccion="La Plata 6364, Aldana",
        coordenadas="-17.96,-67.11",
        contacto="5258446",
        id_categoria=5,  # 1 estrella
        id_tipoestablecimiento=4,  # Residencial
        id_gerentepropietario=ger.id,
        estado=EstadoEstablecimientoEnum.APROBADO,
    )
    # 3 habitaciones: 1 Simple (cap 1), 2 Matrimonial (cap 2 c/u) -> 3 habs, 5 plazas
    h1 = fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est.id, id_tipohabitacion=1, nro_pieza="101", capacidad_maxima=1
    )
    h2 = fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est.id, id_tipohabitacion=2, nro_pieza="201", capacidad_maxima=2
    )
    fakes.habitaciones.create_habitacion_establecimiento(
        id_establecimiento=est.id, id_tipohabitacion=2, nro_pieza="202", capacidad_maxima=2
    )

    # Parte Diaria día 14 de Agosto 2026: 2 bolivianos llegan (I=2)
    fakes.partes.create_parte_con_detalles(
        id_establecimiento=est.id,
        fecha=date(2026, 8, 14),
        sin_movimiento=False,
        observaciones=None,
        registrado_por=u_ger.id,
        estado=EstadoParteDiariaEnum.ENVIADA,
        detalles_data=[
            {
                "tipo_movimiento": TipoMovimientoEnum.LLEGO,
                "nombre_completo": "Huesped Bol 1",
                "nro_ci_pasaporte": "1111111",
                "edad": 30,
                "estado_civil": EstadoCivilEnum.SOLTERO,
                "id_habitacionestablecimiento": h2.id,
                "id_nacionalidad": 1,  # BOL
                "id_profesion": 1,
            },
            {
                "tipo_movimiento": TipoMovimientoEnum.LLEGO,
                "nombre_completo": "Huesped Bol 2",
                "nro_ci_pasaporte": "2222222",
                "edad": 28,
                "estado_civil": EstadoCivilEnum.SOLTERO,
                "id_habitacionestablecimiento": h2.id,
                "id_nacionalidad": 1,  # BOL
                "id_profesion": 1,
            },
        ],
    )

    # Parte Diaria día 15 de Agosto: 2 bolivianos permanecen (P=2) + 1 argentino llega (I=1)
    fakes.partes.create_parte_con_detalles(
        id_establecimiento=est.id,
        fecha=date(2026, 8, 15),
        sin_movimiento=False,
        observaciones=None,
        registrado_por=u_ger.id,
        estado=EstadoParteDiariaEnum.ENVIADA,
        detalles_data=[
            {
                "tipo_movimiento": TipoMovimientoEnum.PERMANECE,
                "nombre_completo": "Huesped Bol 1",
                "id_habitacionestablecimiento": h2.id,
                "id_nacionalidad": 1,  # BOL
            },
            {
                "tipo_movimiento": TipoMovimientoEnum.PERMANECE,
                "nombre_completo": "Huesped Bol 2",
                "id_habitacionestablecimiento": h2.id,
                "id_nacionalidad": 1,  # BOL
            },
            {
                "tipo_movimiento": TipoMovimientoEnum.LLEGO,
                "nombre_completo": "Turista Argentino",
                "nro_ci_pasaporte": "ARG-998877",
                "edad": 35,
                "estado_civil": EstadoCivilEnum.CASADO,
                "id_habitacionestablecimiento": h1.id,
                "id_nacionalidad": 2,  # ARG
                "id_profesion": 2,
            },
        ],
    )
    return est.id, u_ger.correo


def _headers(client, correo: str) -> dict[str, str]:
    tok = client.post(
        "/api/v1/auth/login",
        json={"correo": correo, "password": ADMIN_PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_plazo_entrega_antes_del_dia_6_del_mes_siguiente():
    tz = get_settings().tz
    assert calcular_plazo_entrega_estadistica(2026, 8) == datetime(
        2026, 9, 5, 23, 59, 59, tzinfo=tz
    )
    assert calcular_plazo_entrega_estadistica(2026, 12) == datetime(
        2027, 1, 5, 23, 59, 59, tzinfo=tz
    )


def test_generacion_automatica_respaldo_y_verificacion(
    client, fakes: FakeContainer, monkeypatch: pytest.MonkeyPatch
):
    tz = get_settings().tz
    # 4 de septiembre 2026 -> dentro del plazo para Agosto 2026 (vence 5 sep 23:59:59)
    monkeypatch.setattr(
        EstadisticasHotelerasService,
        "_now_bo",
        staticmethod(lambda: datetime(2026, 9, 4, 18, 0, 0, tzinfo=tz)),
    )

    est_id, ger_email = _setup_establecimiento_con_movimientos_agosto(fakes)
    h_ger = _headers(client, ger_email)
    h_admin = _headers(client, "admin@sidh.gob.bo")

    # 1. Previsualizar estadísticas de Agosto 2026
    prev = client.get(
        f"/api/v1/estadisticas-hoteleras/previsualizar/{est_id}",
        params={"anio": 2026, "mes": 8, "empleados_eventuales": 2},
        headers=h_ger,
    )
    assert prev.status_code == 200
    pdata = prev.json()
    assert pdata["en_plazo"] is True
    assert pdata["ya_generada"] is False
    assert pdata["dias_con_parte_enviada"] == 2
    resumen = pdata["datos_calculados"]["resumen"]
    assert resumen["nacionales"] == {"ingresos": 2, "permanencias": 2, "total": 4}
    assert resumen["extranjeros"] == {"ingresos": 1, "permanencias": 0, "total": 1}
    assert resumen["total"] == {"ingresos": 3, "permanencias": 2, "total": 5}
    assert pdata["datos_calculados"]["seccion_c"]["total_habitaciones"] == 3
    assert pdata["datos_calculados"]["seccion_c"]["total_plazas_camas"] == 5

    # 2. Generar formulario definitivo
    gen = client.post(
        "/api/v1/estadisticas-hoteleras",
        headers=h_ger,
        json={
            "id_establecimiento": est_id,
            "anio": 2026,
            "mes": 8,
            "ciudad": "Oruro",
            "empleados_permanentes": 0,
            "empleados_eventuales": 2,
        },
    )
    assert gen.status_code == 201
    est_stat = gen.json()
    stat_id = est_stat["id"]
    assert est_stat["total_empleados"] == 2
    assert est_stat["total_ingresos_nacionales"] == 2
    assert est_stat["total_permanencias_nacionales"] == 2
    assert est_stat["total_ingresos_extranjeros"] == 1

    # Duplicado en el mismo mes -> 409 Conflict
    dup = client.post(
        "/api/v1/estadisticas-hoteleras",
        headers=h_ger,
        json={"id_establecimiento": est_id, "anio": 2026, "mes": 8},
    )
    assert dup.status_code == 409

    # 3. Subir respaldo físico con validación SHA-256 + HMAC
    png_bytes = _make_png(b"agosto2026")
    up = client.post(
        f"/api/v1/estadisticas-hoteleras/{stat_id}/respaldo",
        headers=h_ger,
        files={"file": ("estadistica_agosto.png", png_bytes, "image/png")},
    )
    assert up.status_code == 200
    assert len(up.json()["respaldo_sha256"]) == 64

    # 4. Admin visualiza respaldo binario y verifica integridad
    dl = client.get(f"/api/v1/estadisticas-hoteleras/{stat_id}/respaldo", headers=h_admin)
    assert dl.status_code == 200
    assert dl.content == png_bytes

    ver = client.get(
        f"/api/v1/estadisticas-hoteleras/{stat_id}/verificar-respaldo", headers=h_admin
    )
    assert ver.status_code == 200
    assert ver.json()["integro"] is True


def test_rechaza_generacion_fuera_de_plazo_dia_6(
    client, fakes: FakeContainer, monkeypatch: pytest.MonkeyPatch
):
    tz = get_settings().tz
    est_id, ger_email = _setup_establecimiento_con_movimientos_agosto(fakes)
    h_ger = _headers(client, ger_email)

    # 6 de septiembre 2026 a las 00:00:01 -> plazo vencido para Agosto 2026
    monkeypatch.setattr(
        EstadisticasHotelerasService,
        "_now_bo",
        staticmethod(lambda: datetime(2026, 9, 6, 0, 0, 1, tzinfo=tz)),
    )
    resp = client.post(
        "/api/v1/estadisticas-hoteleras",
        headers=h_ger,
        json={"id_establecimiento": est_id, "anio": 2026, "mes": 8},
    )
    assert resp.status_code == 422
    assert resp.json()["error"] == "PLAZO_VENCIDO"
