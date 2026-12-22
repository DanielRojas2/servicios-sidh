"""Servicio de Partes Diarias: borrador colaborativo, caché, plazo 11:59 AM y ocupación."""

import unicodedata
from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from app.core.cache import CacheProtocol, get_draft_cache
from app.core.config import get_settings
from app.core.enums import (
    DepartamentoBoliviaEnum,
    EstadoEstablecimientoEnum,
    EstadoHabitacionEnum,
    EstadoParteDiariaEnum,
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
    BorradorCabeceraUpdate,
    BorradorEnviarRequest,
    BorradorEstadoResponse,
    EstadoHabitacionesEstablecimientoResponse,
    HabitacionOcupacionResponse,
    HuespedOcupanteResponse,
    ParteDiariaCreate,
    ParteDiariaDetalleCreate,
    ParteDiariaDetalleResponse,
    ParteDiariaResponse,
    PrevisualizarMovimientosRequest,
    PrevisualizarMovimientosResponse,
    ResumenDiarioResponse,
    VerificacionRespaldoResponse,
)

HORA_INICIO_JORNADA = 6  # 06:00 AM a 06:00 AM del día siguiente
HORA_LIMITE_ENVIO = time(11, 59, 59)  # Hasta las 11:59:59 AM del día siguiente (antes de 12:00 PM)


def _strip_accents(text: str) -> str:
    return "".join(
        ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn"
    )


_DEPARTAMENTOS_INDEX: dict[str, DepartamentoBoliviaEnum] = {
    _strip_accents(dep.value).lower(): dep for dep in DepartamentoBoliviaEnum
}


def calcular_fecha_jornada(now_bo: datetime) -> date:
    """Jornada operativa: de 06:00 AM del día D hasta las 05:59:59 AM del día D+1."""
    if now_bo.hour < HORA_INICIO_JORNADA:
        return now_bo.date() - timedelta(days=1)
    return now_bo.date()


def calcular_ventana_jornada(fecha_jornada: date) -> tuple[datetime, datetime, datetime]:
    """Retorna (ventana_inicio 06:00 D, ventana_fin 06:00 D+1, plazo_limite 11:59:59 D+1)."""
    tz = get_settings().tz
    inicio = datetime.combine(fecha_jornada, time(HORA_INICIO_JORNADA, 0, 0), tzinfo=tz)
    dia_siguiente = fecha_jornada + timedelta(days=1)
    fin = datetime.combine(dia_siguiente, time(HORA_INICIO_JORNADA, 0, 0), tzinfo=tz)
    plazo_limite = datetime.combine(dia_siguiente, HORA_LIMITE_ENVIO, tzinfo=tz)
    return inicio, fin, plazo_limite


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
        cache: CacheProtocol | None = None,
    ):
        self._partes_repo = partes_repo
        self._hab_repo = hab_repo
        self._est_repo = est_repo
        self._dep_repo = dep_repo
        self._cat_repo = cat_repo
        self._audit_repo = audit_repo
        self._storage = storage
        self._cache = cache if cache is not None else get_draft_cache()

    @staticmethod
    def _cache_key(id_establecimiento: int, fecha_jornada: date) -> str:
        return f"borrador:{id_establecimiento}:{fecha_jornada.isoformat()}"

    def _invalidate_draft_cache(self, id_establecimiento: int, fecha_jornada: date) -> None:
        self._cache.delete(self._cache_key(id_establecimiento, fecha_jornada))

    @staticmethod
    def _now_bo() -> datetime:
        return datetime.now(get_settings().tz)

    def _assert_en_plazo(self, fecha_jornada: date, *, now_bo: datetime | None = None) -> None:
        ahora = now_bo or self._now_bo()
        _, _, plazo_limite = calcular_ventana_jornada(fecha_jornada)
        if ahora > plazo_limite:
            raise BusinessRuleError(
                f"El plazo para modificar o enviar la Parte Diaria del {fecha_jornada.isoformat()} "
                f"venció el {plazo_limite.strftime('%Y-%m-%d a las %H:%M:%S')} "
                "(antes de las 12:00 PM).",
                error_code="PLAZO_VENCIDO",
            )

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

    def _validar_y_preparar_detalle(
        self,
        *,
        det: ParteDiariaDetalleCreate,
        id_establecimiento: int,
        hab_map: dict[int, Any],
        now_bo: datetime,
        registrado_por: int,
    ) -> dict[str, Any]:
        hab_est = hab_map.get(det.id_habitacionestablecimiento)
        if hab_est is None:
            hab_est = self._hab_repo.get_habitacion_establecimiento(
                det.id_habitacionestablecimiento
            )
            if hab_est is None:
                raise NotFoundError(f"La habitación {det.id_habitacionestablecimiento} no existe.")
            if hab_est.id_establecimiento != id_establecimiento:
                raise AuthorizationError(
                    "Una de las habitaciones indicadas no pertenece al establecimiento."
                )
            hab_map[hab_est.id] = hab_est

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

        return {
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
            "registrado_por": registrado_por,
        }

    def _validar_capacidad_y_sincronizar(
        self,
        *,
        detalles_list: list[Any],
        hab_map: dict[int, Any],
        sin_movimiento: bool,
        sincronizar_estados: bool,
    ) -> None:
        ocupantes_por_hab: dict[int, int] = defaultdict(int)
        habitaciones_con_salida: set[int] = set()

        for item in detalles_list:
            hab_id = (
                item["id_habitacionestablecimiento"]
                if isinstance(item, dict)
                else item.id_habitacionestablecimiento
            )
            tipo = item["tipo_movimiento"] if isinstance(item, dict) else item.tipo_movimiento
            if hab_id is None:
                continue
            if tipo in (TipoMovimientoEnum.LLEGO, TipoMovimientoEnum.PERMANECE):
                ocupantes_por_hab[hab_id] += 1
            elif tipo == TipoMovimientoEnum.SALIO:
                habitaciones_con_salida.add(hab_id)

        for hab_id, total_ocupantes in ocupantes_por_hab.items():
            hab = hab_map[hab_id]
            if total_ocupantes > hab.capacidad_maxima:
                raise BusinessRuleError(
                    f"La habitación '{hab.nro_pieza}' tiene una capacidad máxima de "
                    f"{hab.capacidad_maxima} persona(s), pero se intentan registrar "
                    f"{total_ocupantes} ocupante(s)."
                )

        if sincronizar_estados and not sin_movimiento:
            for hab in hab_map.values():
                nuevos_ocupantes = ocupantes_por_hab.get(hab.id, 0)
                if nuevos_ocupantes > 0:
                    hab.ocupantes_actuales = nuevos_ocupantes
                    hab.estado = EstadoHabitacionEnum.OCUPADA
                    self._hab_repo.save_habitacion_establecimiento(hab)
                elif (
                    hab.id in habitaciones_con_salida or hab.estado == EstadoHabitacionEnum.OCUPADA
                ):
                    hab.ocupantes_actuales = 0
                    hab.estado = EstadoHabitacionEnum.LIBRE
                    self._hab_repo.save_habitacion_establecimiento(hab)

    def _ocupantes_de_ultima_parte(
        self,
        id_establecimiento: int,
        habitaciones_map: dict[int, Any],
        *,
        solo_enviadas: bool = False,
    ) -> tuple[date | None, dict[int, list[HuespedOcupanteResponse]]]:
        ultima = self._partes_repo.get_latest_parte(id_establecimiento, solo_enviadas=solo_enviadas)
        if ultima is None:
            return None, {}

        ocupantes_por_hab: dict[int, list[HuespedOcupanteResponse]] = defaultdict(list)
        for det in ultima.detalles:
            if det.tipo_movimiento in (TipoMovimientoEnum.LLEGO, TipoMovimientoEnum.PERMANECE):
                hab_id = det.id_habitacionestablecimiento
                if hab_id is None or hab_id not in habitaciones_map:
                    continue
                hab = habitaciones_map[hab_id]
                ocupantes_por_hab[hab_id].append(
                    HuespedOcupanteResponse(
                        nombre_completo=det.nombre_completo,
                        id_habitacionestablecimiento=hab_id,
                        nro_pieza=hab.nro_pieza,
                        id_nacionalidad=det.id_nacionalidad,
                        nro_ci_pasaporte=det.nro_ci_pasaporte,
                    )
                )
        return ultima.fecha, ocupantes_por_hab

    @staticmethod
    def _build_hab_ocupacion_dto(
        hab: Any,
        huespedes: list[HuespedOcupanteResponse],
        *,
        estado_override: EstadoHabitacionEnum | None = None,
        ocupantes_override: int | None = None,
    ) -> HabitacionOcupacionResponse:
        tipo_nombre = hab.tipo_habitacion.tipo_habitacion if hab.tipo_habitacion else None
        return HabitacionOcupacionResponse(
            id=hab.id,
            nro_pieza=hab.nro_pieza,
            tipo_habitacion=tipo_nombre,
            capacidad_maxima=hab.capacidad_maxima,
            ocupantes_actuales=(
                ocupantes_override if ocupantes_override is not None else hab.ocupantes_actuales
            ),
            estado=estado_override if estado_override is not None else hab.estado,
            huespedes_actuales=huespedes,
        )

    # -------------------------------------------------------------------------
    # Flujo Colaborativo de Borrador + Caché (06:00 AM - 06:00 AM / 11:59 AM)
    # -------------------------------------------------------------------------

    def obtener_borrador(
        self,
        *,
        establecimiento_id: int,
        current_user: CurrentUser,
        fecha: date | None = None,
    ) -> BorradorEstadoResponse:
        """Obtiene el borrador colaborativo activo (usando caché con TTL e invalidación)."""
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        now_bo = self._now_bo()
        fecha_jornada = fecha or calcular_fecha_jornada(now_bo)
        inicio, fin, plazo_limite = calcular_ventana_jornada(fecha_jornada)
        en_plazo = now_bo <= plazo_limite
        segundos_restantes = max(0, int((plazo_limite - now_bo).total_seconds()))

        cache_key = self._cache_key(establecimiento_id, fecha_jornada)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return BorradorEstadoResponse(
                id_establecimiento=establecimiento_id,
                fecha_jornada=fecha_jornada,
                ventana_inicio=inicio,
                ventana_fin=fin,
                plazo_limite_envio=plazo_limite,
                en_plazo=en_plazo,
                segundos_restantes=segundos_restantes,
                desde_cache=True,
                parte_diaria=cached,
            )

        parte = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=establecimiento_id, fecha=fecha_jornada
        )
        dto = ParteDiariaResponse.model_validate(parte) if parte is not None else None
        if dto is not None:
            self._cache.set(cache_key, dto, ttl_seconds=300)

        return BorradorEstadoResponse(
            id_establecimiento=establecimiento_id,
            fecha_jornada=fecha_jornada,
            ventana_inicio=inicio,
            ventana_fin=fin,
            plazo_limite_envio=plazo_limite,
            en_plazo=en_plazo,
            segundos_restantes=segundos_restantes,
            desde_cache=False,
            parte_diaria=dto,
        )

    def agregar_movimiento_borrador(
        self,
        *,
        establecimiento_id: int,
        payload: ParteDiariaDetalleCreate,
        current_user: CurrentUser,
        fecha: date | None = None,
        ip_origen: str | None = None,
    ) -> ParteDiariaResponse:
        """Agrega atómicamente una fila al borrador sin pisar registros de otros dependientes."""
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        est = self._est_repo.get_establecimiento(establecimiento_id)
        if est is None:
            raise NotFoundError("Establecimiento no encontrado.")
        if est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo los establecimientos aprobados pueden registrar partes diarias."
            )

        now_bo = self._now_bo()
        fecha_jornada = fecha or calcular_fecha_jornada(now_bo)
        self._assert_en_plazo(fecha_jornada, now_bo=now_bo)

        habitaciones = self._hab_repo.list_by_establecimiento(establecimiento_id)
        hab_map = {h.id: h for h in habitaciones}
        detalle_data = self._validar_y_preparar_detalle(
            det=payload,
            id_establecimiento=establecimiento_id,
            hab_map=hab_map,
            now_bo=now_bo,
            registrado_por=current_user.id,
        )

        parte = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=establecimiento_id, fecha=fecha_jornada
        )
        if parte is not None and parte.estado == EstadoParteDiariaEnum.ENVIADA:
            raise ConflictError(
                "La Parte Diaria de esta jornada ya fue enviada y sellada; no admite cambios."
            )

        detalles_proyectados: list[Any] = list(parte.detalles) if parte is not None else []
        detalles_proyectados.append(detalle_data)
        self._validar_capacidad_y_sincronizar(
            detalles_list=detalles_proyectados,
            hab_map=hab_map,
            sin_movimiento=False,
            sincronizar_estados=False,
        )

        if parte is None:
            parte = self._partes_repo.create_parte_con_detalles(
                id_establecimiento=establecimiento_id,
                fecha=fecha_jornada,
                sin_movimiento=False,
                observaciones=None,
                registrado_por=current_user.id,
                detalles_data=[detalle_data],
                estado=EstadoParteDiariaEnum.BORRADOR,
            )
        else:
            if parte.sin_movimiento:
                parte.sin_movimiento = False
                if parte.observaciones == "S/M":
                    parte.observaciones = None
            parte = self._partes_repo.add_detalle(parte=parte, detalle_data=detalle_data)

        self._invalidate_draft_cache(establecimiento_id, fecha_jornada)
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="BORRADOR_MOVIMIENTO_AGREGADO",
            entidad="ParteDiaria",
            entidad_id=str(parte.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "fecha": fecha_jornada.isoformat(),
                "version": parte.version,
                "tipo_movimiento": payload.tipo_movimiento.value,
            },
        )
        return ParteDiariaResponse.model_validate(parte)

    def eliminar_movimiento_borrador(
        self,
        *,
        establecimiento_id: int,
        detalle_id: int,
        current_user: CurrentUser,
        fecha: date | None = None,
        ip_origen: str | None = None,
    ) -> ParteDiariaResponse:
        """Elimina una fila específica del borrador sin afectar los registros de otros turnos."""
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        now_bo = self._now_bo()
        fecha_jornada = fecha or calcular_fecha_jornada(now_bo)
        self._assert_en_plazo(fecha_jornada, now_bo=now_bo)

        parte = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=establecimiento_id, fecha=fecha_jornada
        )
        if parte is None:
            raise NotFoundError("No existe borrador para esta jornada.")
        if parte.estado == EstadoParteDiariaEnum.ENVIADA:
            raise ConflictError("La Parte Diaria ya fue enviada y no puede modificarse.")

        removed = self._partes_repo.remove_detalle(parte=parte, detalle_id=detalle_id)
        if not removed:
            raise NotFoundError("El movimiento indicado no existe en este borrador.")

        self._invalidate_draft_cache(establecimiento_id, fecha_jornada)
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="BORRADOR_MOVIMIENTO_ELIMINADO",
            entidad="ParteDiaria",
            entidad_id=str(parte.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"detalle_id": detalle_id, "version": parte.version},
        )
        return ParteDiariaResponse.model_validate(parte)

    def actualizar_cabecera_borrador(
        self,
        *,
        establecimiento_id: int,
        payload: BorradorCabeceraUpdate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> ParteDiariaResponse:
        """Actualiza S/M u observaciones en el borrador con control de versión optimista."""
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        now_bo = self._now_bo()
        fecha_jornada = payload.fecha or calcular_fecha_jornada(now_bo)
        self._assert_en_plazo(fecha_jornada, now_bo=now_bo)

        parte = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=establecimiento_id, fecha=fecha_jornada
        )
        if parte is None:
            if payload.sin_movimiento is True:
                parte = self._partes_repo.create_parte_con_detalles(
                    id_establecimiento=establecimiento_id,
                    fecha=fecha_jornada,
                    sin_movimiento=True,
                    observaciones=payload.observaciones or "S/M",
                    registrado_por=current_user.id,
                    detalles_data=[],
                    estado=EstadoParteDiariaEnum.BORRADOR,
                )
                self._invalidate_draft_cache(establecimiento_id, fecha_jornada)
                return ParteDiariaResponse.model_validate(parte)
            raise NotFoundError("No existe borrador para esta jornada.")

        if parte.estado == EstadoParteDiariaEnum.ENVIADA:
            raise ConflictError("La Parte Diaria ya fue enviada y no puede modificarse.")

        if payload.version_esperada is not None and parte.version != payload.version_esperada:
            raise ConflictError(
                f"El borrador fue actualizado por otro usuario (versión actual: {parte.version}). "
                "Recargue los datos antes de continuar.",
                error_code="VERSION_CONFLICT",
            )

        if payload.sin_movimiento is True and parte.detalles:
            raise BusinessRuleError(
                "No puede marcar Sin Movimiento (S/M) mientras existan movimientos cargados."
            )

        if payload.sin_movimiento is not None:
            parte.sin_movimiento = payload.sin_movimiento
            if payload.sin_movimiento and not payload.observaciones and not parte.observaciones:
                parte.observaciones = "S/M"
        if payload.observaciones is not None:
            parte.observaciones = payload.observaciones.strip() or None

        parte.version += 1
        parte = self._partes_repo.save_parte(parte)
        self._invalidate_draft_cache(establecimiento_id, fecha_jornada)
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="BORRADOR_ACTUALIZADO",
            entidad="ParteDiaria",
            entidad_id=str(parte.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"version": parte.version, "sin_movimiento": parte.sin_movimiento},
        )
        return ParteDiariaResponse.model_validate(parte)

    def enviar_borrador(
        self,
        *,
        establecimiento_id: int,
        payload: BorradorEnviarRequest,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> ParteDiariaResponse:
        """Cierra y envía definitivamente el borrador antes de las 12:00 PM del día siguiente."""
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        now_bo = self._now_bo()
        fecha_jornada = payload.fecha or calcular_fecha_jornada(now_bo)
        self._assert_en_plazo(fecha_jornada, now_bo=now_bo)

        parte = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=establecimiento_id, fecha=fecha_jornada
        )
        if parte is None:
            raise NotFoundError("No existe un borrador activo para esta jornada.")
        if parte.estado == EstadoParteDiariaEnum.ENVIADA:
            raise ConflictError("Esta Parte Diaria ya fue enviada anteriormente.")
        if payload.version_esperada is not None and parte.version != payload.version_esperada:
            raise ConflictError(
                f"El borrador fue modificado por otro usuario (versión actual: {parte.version}). "
                "Revise los últimos movimientos antes de enviar.",
                error_code="VERSION_CONFLICT",
            )
        if payload.requerir_respaldo and not parte.respaldo_sha256:
            raise BusinessRuleError(
                "Debe adjuntar el archivo de respaldo físico antes de enviar la Parte Diaria."
            )

        habitaciones = self._hab_repo.list_by_establecimiento(establecimiento_id)
        hab_map = {h.id: h for h in habitaciones}

        if payload.autocompletar_permanecen and not parte.sin_movimiento:
            _, ocupantes_previos = self._ocupantes_de_ultima_parte(
                establecimiento_id, hab_map, solo_enviadas=True
            )
            salidas_keys = {
                (d.id_habitacionestablecimiento, d.nombre_completo.strip().lower())
                for d in parte.detalles
                if d.tipo_movimiento == TipoMovimientoEnum.SALIO
            }
            perm_keys = {
                (d.id_habitacionestablecimiento, d.nombre_completo.strip().lower())
                for d in parte.detalles
                if d.tipo_movimiento == TipoMovimientoEnum.PERMANECE
            }
            for hab_id, lista_huespedes in ocupantes_previos.items():
                for h in lista_huespedes:
                    key = (hab_id, h.nombre_completo.strip().lower())
                    if key not in salidas_keys and key not in perm_keys:
                        parte = self._partes_repo.add_detalle(
                            parte=parte,
                            detalle_data={
                                "tipo_movimiento": TipoMovimientoEnum.PERMANECE,
                                "hora_movimiento": None,
                                "nombre_completo": h.nombre_completo,
                                "procedencia": None,
                                "nro_ci_pasaporte": h.nro_ci_pasaporte,
                                "edad": None,
                                "estado_civil": None,
                                "id_habitacionestablecimiento": hab_id,
                                "id_nacionalidad": h.id_nacionalidad,
                                "id_profesion": None,
                                "registrado_por": current_user.id,
                            },
                        )

        if not parte.sin_movimiento and not parte.detalles:
            raise BusinessRuleError(
                "El borrador no contiene movimientos; agregue registros o márquelo como S/M."
            )

        self._validar_capacidad_y_sincronizar(
            detalles_list=parte.detalles,
            hab_map=hab_map,
            sin_movimiento=parte.sin_movimiento,
            sincronizar_estados=True,
        )

        parte.estado = EstadoParteDiariaEnum.ENVIADA
        parte.enviada_en = datetime.now(UTC)
        parte.version += 1
        parte = self._partes_repo.save_parte(parte)
        self._invalidate_draft_cache(establecimiento_id, fecha_jornada)

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="PARTE_DIARIA_ENVIADA",
            entidad="ParteDiaria",
            entidad_id=str(parte.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "fecha": fecha_jornada.isoformat(),
                "version": parte.version,
                "con_respaldo": parte.respaldo_sha256 is not None,
                "cantidad_detalles": len(parte.detalles),
            },
        )
        return ParteDiariaResponse.model_validate(parte)

    # -------------------------------------------------------------------------
    # Estado de Habitaciones, Previsualización y Carga Directa
    # -------------------------------------------------------------------------

    def estado_habitaciones(
        self, *, establecimiento_id: int, current_user: CurrentUser
    ) -> EstadoHabitacionesEstablecimientoResponse:
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        habitaciones = self._hab_repo.list_by_establecimiento(establecimiento_id)
        hab_map = {h.id: h for h in habitaciones}
        ultima_fecha, ocupantes_map = self._ocupantes_de_ultima_parte(
            establecimiento_id, hab_map, solo_enviadas=True
        )

        ocupadas: list[HabitacionOcupacionResponse] = []
        libres: list[HabitacionOcupacionResponse] = []
        for hab in habitaciones:
            huespedes = ocupantes_map.get(hab.id, [])
            dto = self._build_hab_ocupacion_dto(hab, huespedes)
            if hab.estado == EstadoHabitacionEnum.OCUPADA:
                ocupadas.append(dto)
            else:
                libres.append(dto)

        return EstadoHabitacionesEstablecimientoResponse(
            id_establecimiento=establecimiento_id,
            ultima_fecha_parte=ultima_fecha,
            habitaciones_ocupadas=ocupadas,
            habitaciones_libres=libres,
        )

    def previsualizar_movimientos(
        self,
        *,
        establecimiento_id: int,
        payload: PrevisualizarMovimientosRequest,
        current_user: CurrentUser,
    ) -> PrevisualizarMovimientosResponse:
        self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        habitaciones = self._hab_repo.list_by_establecimiento(establecimiento_id)
        hab_map = {h.id: h for h in habitaciones}
        _, ocupantes_map = self._ocupantes_de_ultima_parte(
            establecimiento_id, hab_map, solo_enviadas=True
        )

        salidas_keys = {
            (s.id_habitacionestablecimiento, s.nombre_completo.strip().lower())
            for s in payload.salidas
        }

        ocupadas_actuales: list[HabitacionOcupacionResponse] = []
        con_permanencia: list[HabitacionOcupacionResponse] = []
        quedan_libres: list[HabitacionOcupacionResponse] = []
        permanecen_sugeridos: list[HuespedOcupanteResponse] = []

        for hab in habitaciones:
            huespedes = ocupantes_map.get(hab.id, [])
            if hab.estado != EstadoHabitacionEnum.OCUPADA and not huespedes:
                continue

            ocupadas_actuales.append(self._build_hab_ocupacion_dto(hab, huespedes))
            restantes = [
                h
                for h in huespedes
                if (hab.id, h.nombre_completo.strip().lower()) not in salidas_keys
            ]
            if restantes:
                permanecen_sugeridos.extend(restantes)
                con_permanencia.append(
                    self._build_hab_ocupacion_dto(
                        hab,
                        restantes,
                        estado_override=EstadoHabitacionEnum.OCUPADA,
                        ocupantes_override=len(restantes),
                    )
                )
            else:
                quedan_libres.append(
                    self._build_hab_ocupacion_dto(
                        hab,
                        [],
                        estado_override=EstadoHabitacionEnum.LIBRE,
                        ocupantes_override=0,
                    )
                )

        return PrevisualizarMovimientosResponse(
            id_establecimiento=establecimiento_id,
            habitaciones_ocupadas=ocupadas_actuales,
            habitaciones_con_permanencia=con_permanencia,
            habitaciones_que_quedan_libres=quedan_libres,
            permanecen_sugeridos=permanecen_sugeridos,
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

        now_bo = self._now_bo()
        fecha_parte = payload.fecha or calcular_fecha_jornada(now_bo)

        existente = self._partes_repo.get_by_establecimiento_y_fecha(
            id_establecimiento=payload.id_establecimiento,
            fecha=fecha_parte,
        )
        if existente is not None:
            raise ConflictError(
                f"Ya existe una Parte Diaria registrada para este establecimiento "
                f"en la fecha {fecha_parte.isoformat()}."
            )

        habitaciones = self._hab_repo.list_by_establecimiento(payload.id_establecimiento)
        hab_map = {h.id: h for h in habitaciones}

        detalles_preparados: list[dict[str, Any]] = []
        salidas_keys: set[tuple[int, str]] = set()
        permanecen_explicitos: set[tuple[int, str]] = set()

        for det in payload.detalles:
            preparado = self._validar_y_preparar_detalle(
                det=det,
                id_establecimiento=payload.id_establecimiento,
                hab_map=hab_map,
                now_bo=now_bo,
                registrado_por=current_user.id,
            )
            if det.tipo_movimiento == TipoMovimientoEnum.SALIO:
                salidas_keys.add((det.id_habitacionestablecimiento, det.nombre_completo.lower()))
            elif det.tipo_movimiento == TipoMovimientoEnum.PERMANECE:
                permanecen_explicitos.add(
                    (det.id_habitacionestablecimiento, det.nombre_completo.lower())
                )
            detalles_preparados.append(preparado)

        if payload.autocompletar_permanecen and not payload.sin_movimiento:
            _, ocupantes_previos = self._ocupantes_de_ultima_parte(
                payload.id_establecimiento, hab_map, solo_enviadas=True
            )
            for hab_id, lista_huespedes in ocupantes_previos.items():
                for h in lista_huespedes:
                    key = (hab_id, h.nombre_completo.strip().lower())
                    if key not in salidas_keys and key not in permanecen_explicitos:
                        detalles_preparados.append(
                            {
                                "tipo_movimiento": TipoMovimientoEnum.PERMANECE,
                                "hora_movimiento": None,
                                "nombre_completo": h.nombre_completo,
                                "procedencia": None,
                                "nro_ci_pasaporte": h.nro_ci_pasaporte,
                                "edad": None,
                                "estado_civil": None,
                                "id_habitacionestablecimiento": hab_id,
                                "id_nacionalidad": h.id_nacionalidad,
                                "id_profesion": None,
                                "registrado_por": current_user.id,
                            }
                        )

        if not payload.sin_movimiento and not detalles_preparados:
            raise BusinessRuleError(
                "No existen movimientos ni permanencias para registrar; marque "
                "'sin_movimiento=true' (S/M)."
            )

        self._validar_capacidad_y_sincronizar(
            detalles_list=detalles_preparados,
            hab_map=hab_map,
            sin_movimiento=payload.sin_movimiento,
            sincronizar_estados=False,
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
            estado=EstadoParteDiariaEnum.ENVIADA,
            enviada_en=datetime.now(UTC),
        )

        self._validar_capacidad_y_sincronizar(
            detalles_list=detalles_preparados,
            hab_map=hab_map,
            sin_movimiento=payload.sin_movimiento,
            sincronizar_estados=True,
        )
        self._invalidate_draft_cache(payload.id_establecimiento, fecha_parte)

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
        parte.version += 1

        updated = self._partes_repo.save_parte(parte)
        self._invalidate_draft_cache(updated.id_establecimiento, updated.fecha)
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

    def obtener_respaldo_archivo(
        self,
        *,
        parte_id: int,
        current_user: CurrentUser,
    ) -> tuple[bytes, str, str, str]:
        """Devuelve (bytes, mime_type, nombre_original, sha256) validando RBAC y anti-BOLA."""
        parte = self._partes_repo.get_by_id(parte_id)
        if parte is None:
            raise NotFoundError("Parte Diaria no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=parte.id_establecimiento, current_user=current_user
        )
        if not parte.respaldo or not parte.respaldo_sha256:
            raise NotFoundError("Esta Parte Diaria aún no tiene un archivo de respaldo cargado.")

        stored_bytes = self._storage.read(parte.respaldo)
        if stored_bytes is None:
            raise NotFoundError("El archivo de respaldo no se encuentra en el almacenamiento.")

        mime_type = parte.respaldo_mime_type or "application/octet-stream"
        filename = parte.respaldo_nombre_original or f"respaldo_{parte.id}"
        return stored_bytes, mime_type, filename, parte.respaldo_sha256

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
        estado: EstadoParteDiariaEnum | None = None,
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
            estado=estado,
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
            respaldo_nombre_original=parte.respaldo_nombre_original,
            respaldo_mime_type=parte.respaldo_mime_type,
            respaldo_sha256=parte.respaldo_sha256,
            llegaron=llegaron,
            salieron=salieron,
            permanecen=permanecen,
        )
