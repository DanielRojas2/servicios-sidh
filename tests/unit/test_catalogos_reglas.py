"""Pruebas unitarias de catálogos, seeder de categorías y regla Categoría A/B solo Alojamiento."""

import pytest

from app.core.enums import DepartamentoBoliviaEnum
from app.core.exceptions import BusinessRuleError
from app.modules.catalogos.service import validate_categoria_para_tipo_establecimiento
from app.seeds.catalogos_seed import TIPOS_HABITACION_INICIALES
from app.seeds.categorias_seed import CATEGORIAS_INICIALES
from tests.conftest import ADMIN_PASSWORD


def test_categorias_seeder_contains_exact_required_values():
    assert CATEGORIAS_INICIALES == (
        "5 estrellas",
        "4 estrellas",
        "3 estrellas",
        "2 estrellas",
        "1 estrella",
        "A",
        "B",
    )


def test_tipos_habitacion_seeder_contains_all_required_types():
    nombres = [nombre for nombre, _ in TIPOS_HABITACION_INICIALES]
    assert nombres == [
        "Simple",
        "Doble",
        "Matrimonial",
        "Triple",
        "Cuádruple",
        "Familiar",
        "Múltiple",
        "Suite",
    ]
    assert all(desc.strip() for _, desc in TIPOS_HABITACION_INICIALES)


def test_departamentos_enum_contains_all_9_bolivian_departments(client):
    resp = client.get("/api/v1/catalogos/departamentos")
    assert resp.status_code == 200
    departamentos = resp.json()
    assert len(departamentos) == 9
    assert set(departamentos) == {d.value for d in DepartamentoBoliviaEnum}


@pytest.mark.parametrize(
    ("categoria", "tipo"),
    [
        ("A", "Alojamiento"),
        ("B", "Alojamiento"),
        ("5 estrellas", "Hotel"),
        ("3 estrellas", "Apart Hotel"),
        ("2 estrellas", "Hostal"),
        ("1 estrella", "Residencial"),
    ],
)
def test_categoria_tipo_valid_combinations(categoria: str, tipo: str):
    validate_categoria_para_tipo_establecimiento(
        categoria_nombre=categoria, tipo_establecimiento_nombre=tipo
    )


@pytest.mark.parametrize(
    ("categoria", "tipo"),
    [
        ("A", "Hotel"),
        ("B", "Hostal"),
        ("A", "Residencial"),
        ("3 estrellas", "Alojamiento"),
        ("1 estrella", "Alojamiento"),
    ],
)
def test_categoria_tipo_invalid_combinations_raise_error(categoria: str, tipo: str):
    with pytest.raises(BusinessRuleError):
        validate_categoria_para_tipo_establecimiento(
            categoria_nombre=categoria, tipo_establecimiento_nombre=tipo
        )


def test_create_new_nacionalidad_dynamically(client):
    tokens = client.post(
        "/api/v1/auth/login",
        json={"correo": "admin@sidh.gob.bo", "password": ADMIN_PASSWORD},
    ).json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    create_resp = client.post(
        "/api/v1/catalogos/nacionalidades",
        headers=headers,
        json={"nacionalidad": "Suiza", "codificacion": "che"},
    )
    assert create_resp.status_code == 201
    assert create_resp.json()["codificacion"] == "CHE"

    dup_resp = client.post(
        "/api/v1/catalogos/nacionalidades",
        headers=headers,
        json={"nacionalidad": "Suiza", "codificacion": "CHE"},
    )
    assert dup_resp.status_code == 409
