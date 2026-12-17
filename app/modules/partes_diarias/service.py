"""Servicio de Partes Diarias con reglas de procedencia, anti-BOLA y resumen diario."""

import unicodedata
from datetime import date, datetime
from typing import Any

from app.core.config import get_settings
from app.core.enums import DepartamentoBoliviaEnum, EstadoEstablecimientoEnum, RolEnum
from app.core.exceptions import AuthorizationError, BusinessRuleError, NotFoundError
from app.core.rbac import CurrentUser
from app.core.security import mask_pii
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.partes_diarias.repository import PartesDiariasRepositoryProtocol
from app.modules.partes_diarias.schemas import (
    ParteDiariaCreate,
    ParteDiariaResponse,
    ParteDiariaSalidaRequest,
    ResumenDiarioResponse,
)


def _strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


_DEPARTAMENTOS_INDEX: dict[str, DepartamentoBoliviaEnum] = {
    _strip_accents(dep.value).lower(): dep for dep in DepartamentoBoliviaEnum
}


def normalizar_y_validar_procedencia(
    *, procedencia: str | None, nacionalidad_nombre: str, nacionalidad_codigo: str
) -> str | None:
    """Regla de procedencia flexible:
    - Campo opcional (None permitido para cualquier nacionalidad).
    - Si la nacionalidad es Bolivia (BOL) y se envía valor, debe pertenecer al ENUM de
      los 9 departamentos de Bolivia.
    - Si es extranjero, campo abierto opcional (se conserva el texto ingresado o None).
    """
    if procedencia is None:
        return None

    es_bolivia = (
        nacionalidad_codigo.strip().upper() == "BOL"
        or nacionalidad_nombre.strip().lower() == "bolivia"
    )
    if es_bolivia:
        key = _strip_accents(procedencia.strip()).lower()
        dep = _DEPARTAMENTOS_INDEX.get(key)
        if dep is None:
            permitidos = ", ".join(d.value for d in DepartamentoBoliviaEnum)
            raise BusinessRuleError(
                f"Para huéspedes de nacionalidad Bolivia, la procedencia debe ser uno de los "
                f"9 departamentos ({permitidos}) o dejarse vacía."
            )
        return dep.value

    return procedencia.strip()


class PartesDiariasService:
    def __init__(
        self,
        partes_repo: PartesDiariasRepositoryProtocol,
        hab_repo: HabitacionesRepositoryProtocol,
        est_repo: EstablecimientosRepositoryProtocol,
        dep_repo: DependientesRepositoryProtocol,
        cat_repo: CatalogosRepositoryProtocol,
        audit_repo: AuditoriaRepositoryProtocol,
    ):
        self._partes_repo = partes_repo
        self._hab_repo = hab_repo
        self._est_repo = est_repo
        self._dep_repo = dep_repo
        self._cat_repo = cat_repo
        self._audit_repo = audit_repo

    def _authorized_establecimiento_ids(self, current_user: CurrentUser) -> list[int] | None:
        """Devuelve None para ADMIN (acceso global), o la lista de IDs permitidos para el rol."""
        if current_user.rol == RolEnum.ADMIN:
            return None
        if current_user.rol == RolEnum.GERENTE_PROPIETARIO:
            gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
            if gerente is None:
                raise NotFoundError("Perfil de gerente/propietario no encontrado.")
            return [e.id for e in self._est_repo.list_establecimientos(gerente_id=gerente.id)]
        if current_user.rol == RolEnum.DEPENDIENTE:
            dep = self._dep_repo.get_by_usuario_id(current_user.id)
            if dep is None:
                raise NotFoundError("Perfil de dependiente no encontrado.")
            return [dep.id_establecimiento]
        raise AuthorizationError("Rol no autorizado.")

    def registrar_ingreso(
        self,
        *,
        payload: ParteDiariaCreate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        hab_est = self._hab_repo.get_habitacion_establecimiento(
            payload.id_habitacionestablecimiento
        )
        if hab_est is None:
            raise NotFoundError("La habitación del establecimiento especificada no existe.")

        allowed_ids = self._authorized_establecimiento_ids(current_user)
        if allowed_ids is not None and hab_est.id_establecimiento not in allowed_ids:
            raise AuthorizationError(
                "No tiene autorización para registrar partes diarias en este establecimiento."
            )

        est = self._est_repo.get_establecimiento(hab_est.id_establecimiento)
        if est is None or est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo los establecimientos aprobados pueden registrar partes diarias."
            )

        nacionalidad = self._cat_repo.get_nacionalidad(payload.id_nacionalidad)
        if nacionalidad is None:
            raise NotFoundError("La nacionalidad seleccionada no existe.")

        profesion = self._cat_repo.get_profesion(payload.id_profesion)
        if profesion is None:
            raise NotFoundError("La profesión seleccionada no existe.")

        procedencia_validada = normalizar_y_validar_procedencia(
            procedencia=payload.procedencia,
            nacionalidad_nombre=nacionalidad.nacionalidad,
            nacionalidad_codigo=nacionalidad.codificacion,
        )

        now_bo = datetime.now(get_settings().tz)
        fecha_ing = payload.fecha_ingreso or now_bo.date()
        hora_ing = payload.hora_ingreso or now_bo.time().replace(microsecond=0)

        parte = self._partes_repo.create_parte(
            nombre_completo=payload.nombre_completo,
            procedencia=procedencia_validada,
            nro_ci_pasaporte=payload.nro_ci_pasaporte,
            edad=payload.edad,
            estado_civil=payload.estado_civil,
            id_habitacionestablecimiento=payload.id_habitacionestablecimiento,
            id_nacionalidad=payload.id_nacionalidad,
            id_profesion=payload.id_profesion,
            fecha_ingreso=fecha_ing,
            hora_ingreso=hora_ing,
            registrado_por=current_user.id,
        )

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="PARTE_DIARIA_INGRESO",
            entidad="ParteDiaria",
            entidad_id=str(parte.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "establecimiento_id": hab_est.id_establecimiento,
                "ci_pasaporte": mask_pii(payload.nro_ci_pasaporte),
                "fecha_ingreso": str(fecha_ing),
            },
        )
        return parte

    def registrar_salida(
        self,
        *,
        parte_id: int,
        payload: ParteDiariaSalidaRequest,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        parte = self._partes_repo.get_by_id(parte_id)
        if parte is None:
            raise NotFoundError("Registro de parte diaria no encontrado.")
        if parte.fecha_salida is not None:
            raise BusinessRuleError("La salida de este huésped ya fue registrada.")

        hab_est = self._hab_repo.get_habitacion_establecimiento(parte.id_habitacionestablecimiento)
        allowed_ids = self._authorized_establecimiento_ids(current_user)
        if allowed_ids is not None and (
            hab_est is None or hab_est.id_establecimiento not in allowed_ids
        ):
            raise AuthorizationError(
                "No tiene autorización para modificar partes diarias de otro establecimiento."
            )

        now_bo = datetime.now(get_settings().tz)
        fecha_sal = payload.fecha_salida or now_bo.date()
        hora_sal = payload.hora_salida or now_bo.time().replace(microsecond=0)

        if fecha_sal < parte.fecha_ingreso:
            raise BusinessRuleError(
                "La fecha de salida no puede ser anterior a la fecha de ingreso."
            )

        parte.fecha_salida = fecha_sal
        parte.hora_salida = hora_sal
        updated = self._partes_repo.save_parte(parte)

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="PARTE_DIARIA_SALIDA",
            entidad="ParteDiaria",
            entidad_id=str(updated.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"fecha_salida": str(fecha_sal)},
        )
        return updated

    def list_partes(
        self,
        *,
        current_user: CurrentUser,
        establecimiento_id: int | None = None,
        fecha_ingreso: date | None = None,
        id_nacionalidad: int | None = None,
        procedencia: str | None = None,
    ) -> list[Any]:
        allowed_ids = self._authorized_establecimiento_ids(current_user)
        if establecimiento_id is not None:
            if allowed_ids is not None and establecimiento_id not in allowed_ids:
                raise AuthorizationError(
                    "No tiene autorización para consultar partes diarias de este establecimiento."
                )
            filter_ids: list[int] | None = [establecimiento_id]
        else:
            filter_ids = allowed_ids

        return self._partes_repo.list_partes(
            establecimiento_ids=filter_ids,
            fecha_ingreso=fecha_ingreso,
            id_nacionalidad=id_nacionalidad,
            procedencia=procedencia,
        )

    def resumen_diario(
        self,
        *,
        current_user: CurrentUser,
        fecha: date,
        establecimiento_id: int | None = None,
    ) -> ResumenDiarioResponse:
        partes = self.list_partes(
            current_user=current_user,
            establecimiento_id=establecimiento_id,
        )
        llegaron: list[ParteDiariaResponse] = []
        salieron: list[ParteDiariaResponse] = []
        permanecen: list[ParteDiariaResponse] = []

        for p in partes:
            dto = ParteDiariaResponse.model_validate(p)
            if p.fecha_ingreso == fecha:
                llegaron.append(dto)
            if p.fecha_salida == fecha:
                salieron.append(dto)
            if p.fecha_ingreso < fecha and (p.fecha_salida is None or p.fecha_salida > fecha):
                permanecen.append(dto)

        return ResumenDiarioResponse(
            fecha=fecha,
            establecimiento_id=establecimiento_id,
            llegaron=llegaron,
            salieron=salieron,
            permanecen=permanecen,
        )
