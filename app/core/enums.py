"""Enumeraciones de dominio para SIDH (Partes Diarias)."""

from enum import StrEnum


class RolEnum(StrEnum):
    """Roles RBAC del sistema (ISO 27001 / PISI)."""

    ADMIN = "ADMIN"
    GERENTE_PROPIETARIO = "GERENTE_PROPIETARIO"
    DEPENDIENTE = "DEPENDIENTE"


class EstadoUsuarioEnum(StrEnum):
    """Estado del ciclo de vida de una cuenta de usuario."""

    PENDIENTE = "PENDIENTE"
    ACTIVO = "ACTIVO"
    RECHAZADO = "RECHAZADO"
    SUSPENDIDO = "SUSPENDIDO"


class EstadoEstablecimientoEnum(StrEnum):
    """Estado de habilitación de un establecimiento de hospedaje."""

    PENDIENTE = "PENDIENTE"
    APROBADO = "APROBADO"
    RECHAZADO = "RECHAZADO"
    SUSPENDIDO = "SUSPENDIDO"


class DepartamentoBoliviaEnum(StrEnum):
    """Los 9 departamentos del Estado Plurinacional de Bolivia."""

    LA_PAZ = "La Paz"
    COCHABAMBA = "Cochabamba"
    SANTA_CRUZ = "Santa Cruz"
    ORURO = "Oruro"
    POTOSI = "Potosí"
    CHUQUISACA = "Chuquisaca"
    TARIJA = "Tarija"
    BENI = "Beni"
    PANDO = "Pando"


class EstadoCivilEnum(StrEnum):
    """Estado civil con nombres completos (<= 10 caracteres)."""

    SOLTERO = "SOLTERO"
    CASADO = "CASADO"
    DIVORCIADO = "DIVORCIADO"
    VIUDO = "VIUDO"
    CONCUBINO = "CONCUBINO"


class TipoMovimientoEnum(StrEnum):
    """Clasificación de cada fila dentro de una Parte Diaria."""

    LLEGO = "LLEGO"
    SALIO = "SALIO"
    PERMANECE = "PERMANECE"


class EstadoHabitacionEnum(StrEnum):
    """Estado operativo de una habitación en un establecimiento."""

    LIBRE = "LIBRE"
    OCUPADA = "OCUPADA"


class EstadoParteDiariaEnum(StrEnum):
    """Ciclo de vida de una Parte Diaria (borrador colaborativo -> envío definitivo)."""

    BORRADOR = "BORRADOR"
    ENVIADA = "ENVIADA"
