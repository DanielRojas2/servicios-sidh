"""Pruebas unitarias de habitaciones por establecimiento (individual, lote, edición y anti-BOLA)."""

from app.core.enums import EstadoEstablecimientoEnum, EstadoUsuarioEnum, RolEnum
from tests.conftest import ADMIN_PASSWORD, FakeContainer


def _setup_hotel_y_usuarios(fakes: FakeContainer, sufijo: str) -> tuple[int, str, str]:
    pw_hash = fakes.auth.get_by_correo("admin@sidh.gob.bo").password_hash
    u_ger = fakes.auth.create_usuario(
        correo=f"ger.{sufijo}@hotel.bo",
        password_hash=pw_hash,
        rol=RolEnum.GERENTE_PROPIETARIO,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    ger = fakes.establecimientos.create_gerente(
        id_usuario=u_ger.id,
        nombres="Luis",
        ap_paterno=f"Morales{sufijo}",
        ap_materno="Velez",
        ci=f"40000{sufijo}",
        celular="75423974",
        correo=u_ger.correo,
    )
    est = fakes.establecimientos.create_establecimiento(
        nombre=f"HOTEL {sufijo}",
        direccion="Calle Sucre 517",
        coordenadas="-17.96,-67.11",
        contacto="25276320",
        id_categoria=1,
        id_tipoestablecimiento=1,
        id_gerentepropietario=ger.id,
        estado=EstadoEstablecimientoEnum.APROBADO,
    )
    u_dep = fakes.auth.create_usuario(
        correo=f"dep.{sufijo}@hotel.bo",
        password_hash=pw_hash,
        rol=RolEnum.DEPENDIENTE,
        estado=EstadoUsuarioEnum.ACTIVO,
    )
    fakes.dependientes.create_dependiente(
        id_usuario=u_dep.id,
        nombres="Ana",
        ap_paterno=f"Quispe{sufijo}",
        ap_materno="Mamani",
        ci=f"41000{sufijo}",
        celular="72300038",
        correo=u_dep.correo,
        id_establecimiento=est.id,
    )
    return est.id, u_ger.correo, u_dep.correo


def _headers(client, correo: str) -> dict[str, str]:
    tok = client.post(
        "/api/v1/auth/login",
        json={"correo": correo, "password": ADMIN_PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}


def test_registro_lote_individual_edicion_y_eliminacion(client, fakes: FakeContainer):
    est_id, ger_email, dep_email = _setup_hotel_y_usuarios(fakes, "A")
    h_ger = _headers(client, ger_email)
    h_dep = _headers(client, dep_email)

    # 1. Registro en lote: 3 habitaciones Simple (101, 102, 103) con capacidad_maxima=1
    lote = client.post(
        f"/api/v1/habitaciones/establecimiento/{est_id}/lote",
        headers=h_ger,
        json={
            "id_tipohabitacion": 1,
            "nros_pieza": ["101", "102", "103"],
            "capacidad_maxima": 1,
            "descripcion": "Primer piso",
        },
    )
    assert lote.status_code == 201
    items = lote.json()
    assert len(items) == 3
    assert [i["nro_pieza"] for i in items] == ["101", "102", "103"]
    assert items[0]["capacidad_maxima"] == 1
    assert items[0]["ocupantes_actuales"] == 0
    assert items[0]["estado"] == "LIBRE"
    assert items[0]["tipo_habitacion"]["tipo_habitacion"] == "Simple"

    # 2. Registro individual de pieza 201 (Matrimonial, capacidad 2)
    ind = client.post(
        f"/api/v1/habitaciones/establecimiento/{est_id}",
        headers=h_ger,
        json={"id_tipohabitacion": 2, "nro_pieza": "201", "capacidad_maxima": 2},
    )
    assert ind.status_code == 201
    assert ind.json()["capacidad_maxima"] == 2
    assert ind.json()["estado"] == "LIBRE"
    hab_201_id = ind.json()["id"]

    # 3. Duplicado de número de pieza en el mismo establecimiento -> 409
    dup = client.post(
        f"/api/v1/habitaciones/establecimiento/{est_id}",
        headers=h_ger,
        json={"id_tipohabitacion": 1, "nro_pieza": "101"},
    )
    assert dup.status_code == 409

    # 4. Dependiente del mismo establecimiento puede listar habitaciones
    list_dep = client.get(f"/api/v1/habitaciones/establecimiento/{est_id}", headers=h_dep)
    assert list_dep.status_code == 200
    assert len(list_dep.json()) == 4

    # 5. Actualizar pieza 201 -> 201-A
    upd = client.patch(
        f"/api/v1/habitaciones/{hab_201_id}",
        headers=h_ger,
        json={"nro_pieza": "201-A", "descripcion": "Con balcón"},
    )
    assert upd.status_code == 200
    assert upd.json()["nro_pieza"] == "201-A"

    # 6. Eliminar pieza 201-A
    dele = client.delete(f"/api/v1/habitaciones/{hab_201_id}", headers=h_ger)
    assert dele.status_code == 204
    assert (
        len(client.get(f"/api/v1/habitaciones/establecimiento/{est_id}", headers=h_ger).json()) == 3
    )


def test_anti_bola_en_habitaciones(client, fakes: FakeContainer):
    est1_id, ger1_email, _ = _setup_hotel_y_usuarios(fakes, "X")
    est2_id, _, dep2_email = _setup_hotel_y_usuarios(fakes, "Y")

    h_ger1 = _headers(client, ger1_email)
    h_dep2 = _headers(client, dep2_email)

    # Gerente 1 no puede registrar habitaciones en establecimiento 2
    resp = client.post(
        f"/api/v1/habitaciones/establecimiento/{est2_id}/lote",
        headers=h_ger1,
        json={"id_tipohabitacion": 1, "nros_pieza": ["101"]},
    )
    assert resp.status_code == 403

    # Dependiente 2 no puede listar habitaciones del establecimiento 1
    resp2 = client.get(f"/api/v1/habitaciones/establecimiento/{est1_id}", headers=h_dep2)
    assert resp2.status_code == 403
