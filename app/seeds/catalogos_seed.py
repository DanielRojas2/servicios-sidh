"""Seeders idempotentes para Tipos, Nacionalidades, Profesiones y Tipos de Habitación."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.catalogos.models import (
    Nacionalidad,
    Profesion,
    TipoEstablecimiento,
    TipoHabitacion,
)

TIPOS_ESTABLECIMIENTO_INICIALES: tuple[str, ...] = (
    "Hotel",
    "Apart Hotel",
    "Hostal",
    "Residencial",
    "Alojamiento",
)

NACIONALIDADES_INICIALES: tuple[tuple[str, str], ...] = (
    ("Bolivia", "BOL"),
    ("Argentina", "ARG"),
    ("Perú", "PER"),
    ("Chile", "CHL"),
    ("Brasil", "BRA"),
    ("Paraguay", "PRY"),
    ("Uruguay", "URY"),
    ("Colombia", "COL"),
    ("Ecuador", "ECU"),
    ("Venezuela", "VEN"),
    ("México", "MEX"),
    ("Estados Unidos", "USA"),
    ("Canadá", "CAN"),
    ("España", "ESP"),
    ("Francia", "FRA"),
    ("Alemania", "DEU"),
    ("Italia", "ITA"),
    ("Reino Unido", "GBR"),
    ("China", "CHN"),
    ("Japón", "JPN"),
    ("Corea del Sur", "KOR"),
)

PROFESIONES_INICIALES: tuple[str, ...] = (
    "Estudiante",
    "Comerciante",
    "Ingeniero",
    "Médico",
    "Abogado",
    "Docente",
    "Contador",
    "Técnico",
    "Conductor",
    "Empleado",
    "Independiente",
    "Turista",
    "Otro",
)

TIPOS_HABITACION_INICIALES: tuple[tuple[str, str], ...] = (
    ("Simple", "Habitación para una persona."),
    ("Doble", "Habitación para dos personas con camas individuales."),
    ("Matrimonial", "Habitación para pareja de una cama."),
    ("Triple", "Habitación para tres personas."),
    ("Cuádruple", "Habitación para cuatro personas."),
    ("Familiar", "Habitación amplia para grupos familiares."),
    ("Múltiple", "Habitación compartida con capacidad para múltiples personas."),
    ("Suite", "Habitación de mayor comodidad y beneficios extra."),
)


def seed_catalogos(db: Session) -> dict[str, int]:
    """Ejecuta todos los seeders de catálogos de forma idempotente."""
    resumen = {
        "tipos_establecimiento": 0,
        "nacionalidades": 0,
        "profesiones": 0,
        "tipos_habitacion": 0,
    }

    existentes_tipos = set(db.scalars(select(TipoEstablecimiento.tipo_establecimiento)).all())
    for tipo in TIPOS_ESTABLECIMIENTO_INICIALES:
        if tipo not in existentes_tipos:
            db.add(TipoEstablecimiento(tipo_establecimiento=tipo))
            resumen["tipos_establecimiento"] += 1

    existentes_cods = set(db.scalars(select(Nacionalidad.codificacion)).all())
    for nombre, codigo in NACIONALIDADES_INICIALES:
        if codigo not in existentes_cods:
            db.add(Nacionalidad(nacionalidad=nombre, codificacion=codigo))
            resumen["nacionalidades"] += 1

    existentes_prof = set(db.scalars(select(Profesion.profesion)).all())
    for prof in PROFESIONES_INICIALES:
        if prof not in existentes_prof:
            db.add(Profesion(profesion=prof))
            resumen["profesiones"] += 1

    existentes_th = {
        th.tipo_habitacion: th for th in db.scalars(select(TipoHabitacion)).all()
    }
    actualizados_th = 0
    for th_nombre, th_desc in TIPOS_HABITACION_INICIALES:
        existente = existentes_th.get(th_nombre)
        if existente is None:
            db.add(TipoHabitacion(tipo_habitacion=th_nombre, descripcion=th_desc))
            resumen["tipos_habitacion"] += 1
        elif existente.descripcion != th_desc:
            existente.descripcion = th_desc
            actualizados_th += 1

    if any(resumen.values()) or actualizados_th:
        db.commit()
    return resumen
