"""Servicio Maestro-Detalle de Partes Diarias con S/M, respaldo único e integridad HMAC."""

import unicodedata
from datetime import date, datetime
from typing import Any

from app.core.config import get_settings
from app.core.enums import (
    DepartamentoBoliviaEnum,
    EstadoEstablecimientoEnum,
    RolEnum,
    TipoMovimientoEnum,
)
from app.core.exceptions import (
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
)
from app.core.rbac import CurrentUser
from app.core.security import mask_pii
from app.core.storage import (
    FileStorageProtocol,
    validate_respaldo_file,
    verify_respaldo_integrity,
)
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.partes_diarias.repository import PartesDiariasRepositoryProtocol
from app.modules.partes_diarias.schemas import (
    ParteDiariaCreate,
    ParteDiariaDetalleResponse,
    ResumenDiarioResponse,
    VerificacionRespaldoResponse,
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
    - Opcional (None permitido para cualquier nacionalidad).
    - Si es Bolivia (BOL) y se envía valor, debe pertenecer al ENUM de los 9 departamentos.
    - Si es extranjero, campo de texto abierto opcional.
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
        storage: FileStorageProtocol,
    ):
        self._partes_repo = partes_repo
        self._hab_repo = hab_repo
        self._est_repo = est_repo
        self._dep_repo = dep_repo
        self._cat_repo = cat_repo
        self._audit_repo = audit_repo
        self._storage = storage

    def _authorized_establecimiento_ids(self, current_user: CurrentUser) -> list[int] | None:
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

    def _assert_establecimiento_access(
        self, *, id_establecimiento: int, current_user: CurrentUser
    ) -> None:
        allowed_ids = self._authorized_establecimiento_ids(current_user)
        if allowed_ids is not None and id_establecimiento not in allowed_ids:
            raise AuthorizationError(
                "No tiene autorización para operar sobre este establecimiento."
            )

    def registrar_parte_diaria(
        self,
        *,
        payload: ParteDiariaCreate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        self._assert_establecimiento_access(
            id_establecimiento=payload.id_establecimiento, current_user=current_user
        )
        est = self._est_repo.get_establecimiento(payload.id_establecimiento)
        if est is None:
            raise NotFoundError("Establecimiento no encontrado.")
        if est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo los establecimientos aprobados pueden registrar partes diarias."
            )

        now_bo = datetime.now(get_settings().tz)
        fecha_parte = payload.fecha or now_bo.date()

        existente = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=payload.id_establecimiento,
            fecha=fecha_parte,
        )
        if existente is not None:
            raise ConflictError(
                f"Ya existe una Parte Diaria registrada para este establecimiento "
                f"en la fecha {fecha_parte.isoformat()}."
            )

        detalles_preparados: list[dict[str, Any]] = []
        for det in payload.detalles:
            if det.id_habitacionestablecimiento is not None:
                hab_est = self._hab_repo.get_habitacion_establecimiento(
                    det.id_habitacionestablecimiento
                )
                if hab_est is None:
                    raise NotFoundError(
                        f"La habitación {det.id_habitacionestablecimiento} no existe."
                    )
                if hab_est.id_establecimiento != payload.id_establecimiento:
                    raise AuthorizationError(
                        "Una de las habitaciones indicadas no pertenece al establecimiento."
                    )

            procedencia_validada = det.procedencia
            if det.id_nacionalidad is not None:
                nac = self._cat_repo.get_nacionalidad(det.id_nacionalidad)
                if nac is None:
                    raise NotFoundError(
                        f"La nacionalidad {det.id_nacionalidad} seleccionada no existe."
                    )
                procedencia_validada = normalizar_y_validar_procedencia(
                    procedencia=det.procedencia,
                    nacionalidad_nombre=nac.nacionalidad,
                    nacionalidad_codigo=nac.codificacion,
                )

            if det.id_profesion is not None:
                if self._cat_repo.get_profesion(det.id_profesion) is None:
                    raise NotFoundError(f"La profesión {det.id_profesion} seleccionada no existe.")

            hora_mov = det.hora_movimiento
            if hora_mov is None and det.tipo_movimiento == TipoMovimientoEnum.LLEGO:
                hora_mov = now_bo.time().replace(microsecond=0)

            detalles_preparados.append(
                {
                    "tipo_movimiento": det.tipo_movimiento,
                    "hora_movimiento": hora_mov,
                    "nombre_completo": det.nombre_completo,
                    "procedencia": procedencia_validada,
                    "nro_ci_pasaporte": det.nro_ci_pasaporte,
                    "edad": det.edad,
                    "estado_civil": det.estado_civil,
                    "id_habitacionestablecimiento": det.id_habitacionestablecimiento,
                    "id_nacionalidad": det.id_nacionalidad,
                    "id_profesion": det.id_profesion,
                }
            )

        observaciones = payload.observaciones
        if payload.sin_movimiento and not observaciones:
            observaciones = "S/M"

        parte = self._partes_repo.create_parte_con_detalles(
            id_establecimiento=payload.id_establecimiento,
            fecha=fecha_parte,
            sin_movimiento=payload.sin_movimiento,
            observaciones=observaciones,
            registrado_por=current_user.id,
            detalles_data=detalles_preparados,
        )

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="PARTE_DIARIA_CREADA",
            entidad="ParteDiaria",
            entidad_id=str(parte.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "id_establecimiento": payload.id_establecimiento,
                "fecha": fecha_parte.isoformat(),
                "sin_movimiento": payload.sin_movimiento,
                "cantidad_detalles": len(detalles_preparados),
                "docs_enmascarados": [
                    mask_pii(d["nro_ci_pasaporte"])
                    for d in detalles_preparados[:5]
                    if d["nro_ci_pasaporte"]
                ],
            },
        )
        return parte

    def cargar_respaldo(
        self,
        *,
        parte_id: int,
        content: bytes,
        filename: str | None,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        parte = self._partes_repo.get_by_id(parte_id)
        if parte is None:
            raise NotFoundError("Parte Diaria no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=parte.id_establecimiento, current_user=current_user
        )
        if parte.respaldo_sha256 is not None:
            raise ConflictError(
                "Esta Parte Diaria ya cuenta con un archivo de respaldo sellado e inmutable."
            )

        validado = validate_respaldo_file(
            content=content,
            filename=filename,
            id_establecimiento=parte.id_establecimiento,
            fecha=parte.fecha,
        )

        if self._partes_repo.exists_respaldo_sha256(validado.sha256):
            raise ConflictError(
                "El archivo de respaldo ya fue registrado previamente en otra Parte Diaria "
                "(duplicado detectado por huella criptográfica SHA-256)."
            )

        storage_key = self._storage.save(
            content=content,
            extension=validado.extension,
            subdir=f"est_{parte.id_establecimiento}",
        )

        parte.respaldo = storage_key
        parte.respaldo_nombre_original = validado.nombre_original
        parte.respaldo_mime_type = validado.mime_type
        parte.respaldo_tamano_bytes = validado.tamano_bytes
        parte.respaldo_sha256 = validado.sha256
        parte.respaldo_hmac = validado.hmac_sello
        parte.respaldo_metadatos = validado.metadatos

        updated = self._partes_repo.save_parte(parte)
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="PARTE_DIARIA_RESPALDO_CARGADO",
            entidad="ParteDiaria",
            entidad_id=str(updated.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "mime_type": validado.mime_type,
                "tamano_bytes": validado.tamano_bytes,
                "sha256_prefijo": validado.sha256[:12],
            },
        )
        return updated

    def verificar_respaldo(
        self,
        *,
        parte_id: int,
        current_user: CurrentUser,
    ) -> VerificacionRespaldoResponse:
        parte = self._partes_repo.get_by_id(parte_id)
        if parte is None:
            raise NotFoundError("Parte Diaria no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=parte.id_establecimiento, current_user=current_user
        )
        if not parte.respaldo or not parte.respaldo_sha256 or not parte.respaldo_hmac:
            raise NotFoundError("Esta Parte Diaria aún no tiene un archivo de respaldo cargado.")

        stored_bytes = self._storage.read(parte.respaldo)
        if stored_bytes is None:
            return VerificacionRespaldoResponse(
                parte_id=parte.id,
                integro=False,
                respaldo_sha256=parte.respaldo_sha256,
                motivos=["El archivo de respaldo no se encuentra en el almacenamiento."],
            )

        integro, motivos = verify_respaldo_integrity(
            content=stored_bytes,
            id_establecimiento=parte.id_establecimiento,
            fecha=parte.fecha,
            expected_sha256=parte.respaldo_sha256,
            expected_hmac=parte.respaldo_hmac,
            expected_tamano=parte.respaldo_tamano_bytes or 0,
            expected_mime=parte.respaldo_mime_type or "",
        )
        return VerificacionRespaldoResponse(
            parte_id=parte.id,
            integro=integro,
            respaldo_sha256=parte.respaldo_sha256,
            motivos=motivos,
        )

    def get_parte_diaria(self, *, parte_id: int, current_user: CurrentUser) -> Any:
        parte = self._partes_repo.get_by_id(parte_id)
        if parte is None:
            raise NotFoundError("Parte Diaria no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=parte.id_establecimiento, current_user=current_user
        )
        return parte

    def list_partes(
        self,
        *,
        current_user: CurrentUser,
        establecimiento_id: int | None = None,
        fecha: date | None = None,
        sin_movimiento: bool | None = None,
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
            fecha=fecha,
            sin_movimiento=sin_movimiento,
        )

    def resumen_diario(
        self,
        *,
        current_user: CurrentUser,
        fecha: date,
        establecimiento_id: int,
    ) -> ResumenDiarioResponse:
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        parte = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=establecimiento_id, fecha=fecha
        )
        if parte is None:
            raise NotFoundError(
                f"No existe una Parte Diaria registrada para el establecimiento "
                f"{establecimiento_id} en la fecha {fecha.isoformat()}."
            )

        llegaron: list[ParteDiariaDetalleResponse] = []
        salieron: list[ParteDiariaDetalleResponse] = []
        permanecen: list[ParteDiariaDetalleResponse] = []

        for det in parte.detalles:
            dto = ParteDiariaDetalleResponse.model_validate(det)
            if det.tipo_movimiento == TipoMovimientoEnum.LLEGO:
                llegaron.append(dto)
            elif det.tipo_movimiento == TipoMovimientoEnum.SALIO:
                salieron.append(dto)
            elif det.tipo_movimiento == TipoMovimientoEnum.PERMANECE:
                permanecen.append(dto)

        return ResumenDiarioResponse(
            id_partediaria=parte.id,
            fecha=parte.fecha,
            id_establecimiento=parte.id_establecimiento,
            sin_movimiento=parte.sin_movimiento,
            observaciones=parte.observaciones,
            respaldo=parte.respaldo,
            respaldo_sha256=parte.respaldo_sha256,
            llegaron=llegaron,
            salieron=salieron,
            permanecen=permanecen,
        )
