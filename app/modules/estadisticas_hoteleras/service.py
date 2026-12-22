"""Servicio de Estadísticas Hoteleras: cálculo automático, plazo día 5 23:59:59 y respaldo."""

import calendar
from collections import defaultdict
from datetime import date, datetime, time
from typing import Any

from app.core.config import get_settings
from app.core.enums import (
    EstadoEstablecimientoEnum,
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
from app.core.storage import (
    FileStorageProtocol,
    validate_respaldo_file,
    verify_respaldo_integrity,
)
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.estadisticas_hoteleras.repository import EstadisticasRepositoryProtocol
from app.modules.estadisticas_hoteleras.schemas import (
    EstadisticaHoteleraCreate,
    PrevisualizacionEstadisticaResponse,
    VerificacionRespaldoEstadisticaResponse,
)
from app.modules.habitaciones.repository import HabitacionesRepositoryProtocol
from app.modules.partes_diarias.repository import PartesDiariasRepositoryProtocol

MESES_ES: dict[int, str] = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


def calcular_plazo_entrega_estadistica(anio: int, mes: int) -> datetime:
    """Límite legal: antes del día 6 del mes siguiente (día 5 a las 23:59:59 hora Bolivia)."""
    tz = get_settings().tz
    if mes == 12:
        next_year, next_month = anio + 1, 1
    else:
        next_year, next_month = anio, mes + 1
    return datetime.combine(date(next_year, next_month, 5), time(23, 59, 59), tzinfo=tz)


class EstadisticasHotelerasService:
    def __init__(
        self,
        stats_repo: EstadisticasRepositoryProtocol,
        partes_repo: PartesDiariasRepositoryProtocol,
        hab_repo: HabitacionesRepositoryProtocol,
        est_repo: EstablecimientosRepositoryProtocol,
        dep_repo: DependientesRepositoryProtocol,
        cat_repo: CatalogosRepositoryProtocol,
        audit_repo: AuditoriaRepositoryProtocol,
        storage: FileStorageProtocol,
    ):
        self._stats_repo = stats_repo
        self._partes_repo = partes_repo
        self._hab_repo = hab_repo
        self._est_repo = est_repo
        self._dep_repo = dep_repo
        self._cat_repo = cat_repo
        self._audit_repo = audit_repo
        self._storage = storage

    @staticmethod
    def _now_bo() -> datetime:
        return datetime.now(get_settings().tz)

    def _assert_en_plazo(self, *, anio: int, mes: int, now_bo: datetime | None = None) -> None:
        ahora = now_bo or self._now_bo()
        plazo = calcular_plazo_entrega_estadistica(anio, mes)
        if ahora > plazo:
            raise BusinessRuleError(
                f"El plazo de entrega de Estadísticas Hoteleras para {MESES_ES[mes]} {anio} "
                f"venció el {plazo.strftime('%Y-%m-%d a las %H:%M:%S')} (antes del día 6).",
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
    ) -> Any:
        allowed_ids = self._authorized_establecimiento_ids(current_user)
        if allowed_ids is not None and id_establecimiento not in allowed_ids:
            raise AuthorizationError(
                "No tiene autorización para operar sobre este establecimiento."
            )
        est = self._est_repo.get_establecimiento(id_establecimiento)
        if est is None:
            raise NotFoundError("Establecimiento no encontrado.")
        return est

    def _construir_formulario_mensual(
        self,
        *,
        est: Any,
        anio: int,
        mes: int,
        ciudad: str,
        empleados_permanentes: int,
        empleados_eventuales: int,
    ) -> tuple[dict[str, Any], dict[str, int]]:
        """Construye Secciones A, B, C, Matriz Días x Nacionalidades (I/P) y Resumen."""
        categoria = self._cat_repo.get_categoria(est.id_categoria)
        tipo_est = self._cat_repo.get_tipo_establecimiento(est.id_tipoestablecimiento)
        habitaciones = self._hab_repo.list_by_establecimiento(est.id)

        # Sección C: Habitaciones por tipo y total plazas (camas)
        conteo_por_tipo: dict[str, int] = defaultdict(int)
        total_plazas = 0
        for hab in habitaciones:
            nombre_tipo = hab.tipo_habitacion.tipo_habitacion if hab.tipo_habitacion else "Otro"
            conteo_por_tipo[nombre_tipo] += 1
            total_plazas += hab.capacidad_maxima

        # Recopilar partes diarias ENVIADAS del mes
        partes_est = self._partes_repo.list_partes(
            establecimiento_ids=[est.id],
            estado=EstadoParteDiariaEnum.ENVIADA,
        )
        partes_mes = [p for p in partes_est if p.fecha.year == anio and p.fecha.month == mes]

        # Mapa de nacionalidades
        nacs = {n.id: n for n in self._cat_repo.list_nacionalidades()}
        dias_del_mes = calendar.monthrange(anio, mes)[1]

        # Matriz: {codigo_nac: {dia: {"I": int, "P": int}}}
        matriz_por_nac: dict[str, dict[int, dict[str, int]]] = defaultdict(
            lambda: defaultdict(lambda: {"I": 0, "P": 0})
        )
        etiquetas_nac: dict[str, str] = {}
        totales_nac: dict[str, dict[str, int]] = defaultdict(lambda: {"I": 0, "P": 0})

        ing_nal = 0
        perm_nal = 0
        ing_ext = 0
        perm_ext = 0

        for parte in partes_mes:
            dia = parte.fecha.day
            for det in parte.detalles:
                if det.tipo_movimiento not in (
                    TipoMovimientoEnum.LLEGO,
                    TipoMovimientoEnum.PERMANECE,
                ):
                    continue
                nac = nacs.get(det.id_nacionalidad) if det.id_nacionalidad else None
                codigo = nac.codificacion.upper() if nac else "OTRO"
                nombre_nac = nac.nacionalidad if nac else "Otros"
                es_bolivia = codigo == "BOL" or nombre_nac.strip().lower() == "bolivia"
                etiquetas_nac[codigo] = nombre_nac

                if det.tipo_movimiento == TipoMovimientoEnum.LLEGO:
                    matriz_por_nac[codigo][dia]["I"] += 1
                    totales_nac[codigo]["I"] += 1
                    if es_bolivia:
                        ing_nal += 1
                    else:
                        ing_ext += 1
                else:
                    matriz_por_nac[codigo][dia]["P"] += 1
                    totales_nac[codigo]["P"] += 1
                    if es_bolivia:
                        perm_nal += 1
                    else:
                        perm_ext += 1

        # Ordenar columnas con Bolivia primero y luego alfabéticamente
        codigos_ordenados = sorted(
            etiquetas_nac.keys(),
            key=lambda c: (0 if c == "BOL" else 1, etiquetas_nac[c]),
        )
        columnas_nacionalidades = [
            {
                "codigo": c,
                "nacionalidad": etiquetas_nac[c],
                "total_ingresos": totales_nac[c]["I"],
                "total_permanencias": totales_nac[c]["P"],
            }
            for c in codigos_ordenados
        ]

        filas_dias = []
        for dia in range(1, dias_del_mes + 1):
            movimientos_dia = {
                c: {
                    "ingresos": matriz_por_nac[c][dia]["I"],
                    "permanencias": matriz_por_nac[c][dia]["P"],
                }
                for c in codigos_ordenados
                if matriz_por_nac[c][dia]["I"] > 0 or matriz_por_nac[c][dia]["P"] > 0
            }
            filas_dias.append({"dia": dia, "nacionalidades": movimientos_dia})

        total_empleados = empleados_permanentes + empleados_eventuales
        datos_calculados: dict[str, Any] = {
            "seccion_a": {
                "mes": mes,
                "mes_nombre": MESES_ES[mes],
                "anio": anio,
                "ciudad": ciudad,
                "nombre_establecimiento": est.nombre,
                "direccion": est.direccion,
                "categoria": categoria.categoria if categoria else None,
                "tipo_establecimiento": tipo_est.tipo_establecimiento if tipo_est else None,
            },
            "seccion_b": {
                "empleados_permanentes": empleados_permanentes,
                "empleados_eventuales": empleados_eventuales,
                "total_empleados": total_empleados,
            },
            "seccion_c": {
                "habitaciones_por_tipo": dict(sorted(conteo_por_tipo.items())),
                "total_habitaciones": len(habitaciones),
                "total_plazas_camas": total_plazas,
            },
            "dias_del_mes": dias_del_mes,
            "dias_con_parte_enviada": len(partes_mes),
            "nacionalidades": columnas_nacionalidades,
            "matriz_diaria": filas_dias,
            "resumen": {
                "nacionales": {
                    "ingresos": ing_nal,
                    "permanencias": perm_nal,
                    "total": ing_nal + perm_nal,
                },
                "extranjeros": {
                    "ingresos": ing_ext,
                    "permanencias": perm_ext,
                    "total": ing_ext + perm_ext,
                },
                "total": {
                    "ingresos": ing_nal + ing_ext,
                    "permanencias": perm_nal + perm_ext,
                    "total": ing_nal + perm_nal + ing_ext + perm_ext,
                },
            },
        }
        totales = {
            "total_empleados": total_empleados,
            "total_habitaciones": len(habitaciones),
            "total_plazas_camas": total_plazas,
            "total_ingresos_nacionales": ing_nal,
            "total_permanencias_nacionales": perm_nal,
            "total_ingresos_extranjeros": ing_ext,
            "total_permanencias_extranjeros": perm_ext,
            "dias_con_parte_enviada": len(partes_mes),
        }
        return datos_calculados, totales

    def previsualizar(
        self,
        *,
        establecimiento_id: int,
        anio: int,
        mes: int,
        current_user: CurrentUser,
        ciudad: str = "Oruro",
        empleados_permanentes: int = 0,
        empleados_eventuales: int = 0,
    ) -> PrevisualizacionEstadisticaResponse:
        est = self._assert_establecimiento_access(
            id_establecimiento=establecimiento_id, current_user=current_user
        )
        now_bo = self._now_bo()
        plazo = calcular_plazo_entrega_estadistica(anio, mes)
        en_plazo = now_bo <= plazo
        segundos = max(0, int((plazo - now_bo).total_seconds()))

        existente = self._stats_repo.get_by_establecimiento_y_periodo(
            id_establecimiento=establecimiento_id, anio=anio, mes=mes
        )
        datos, totales = self._construir_formulario_mensual(
            est=est,
            anio=anio,
            mes=mes,
            ciudad=ciudad,
            empleados_permanentes=empleados_permanentes,
            empleados_eventuales=empleados_eventuales,
        )
        return PrevisualizacionEstadisticaResponse(
            id_establecimiento=establecimiento_id,
            anio=anio,
            mes=mes,
            plazo_limite_entrega=plazo,
            en_plazo=en_plazo,
            segundos_restantes=segundos,
            ya_generada=existente is not None,
            dias_con_parte_enviada=totales["dias_con_parte_enviada"],
            datos_calculados=datos,
        )

    def generar_estadistica(
        self,
        *,
        payload: EstadisticaHoteleraCreate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        est = self._assert_establecimiento_access(
            id_establecimiento=payload.id_establecimiento, current_user=current_user
        )
        if est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo los establecimientos aprobados pueden generar Estadísticas Hoteleras."
            )

        self._assert_en_plazo(anio=payload.anio, mes=payload.mes)

        existente = self._stats_repo.get_by_establecimiento_y_periodo(
            id_establecimiento=payload.id_establecimiento,
            anio=payload.anio,
            mes=payload.mes,
        )
        if existente is not None:
            raise ConflictError(
                f"Ya existe una Estadística Hotelera generada para {MESES_ES[payload.mes]} "
                f"{payload.anio} en este establecimiento."
            )

        datos, totales = self._construir_formulario_mensual(
            est=est,
            anio=payload.anio,
            mes=payload.mes,
            ciudad=payload.ciudad,
            empleados_permanentes=payload.empleados_permanentes,
            empleados_eventuales=payload.empleados_eventuales,
        )

        item = self._stats_repo.create_estadistica(
            id_establecimiento=payload.id_establecimiento,
            anio=payload.anio,
            mes=payload.mes,
            ciudad=payload.ciudad,
            empleados_permanentes=payload.empleados_permanentes,
            empleados_eventuales=payload.empleados_eventuales,
            total_empleados=totales["total_empleados"],
            total_habitaciones=totales["total_habitaciones"],
            total_plazas_camas=totales["total_plazas_camas"],
            total_ingresos_nacionales=totales["total_ingresos_nacionales"],
            total_permanencias_nacionales=totales["total_permanencias_nacionales"],
            total_ingresos_extranjeros=totales["total_ingresos_extranjeros"],
            total_permanencias_extranjeros=totales["total_permanencias_extranjeros"],
            datos_calculados=datos,
            observaciones=payload.observaciones,
            registrado_por=current_user.id,
        )

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="ESTADISTICA_HOTELERA_GENERADA",
            entidad="EstadisticaHotelera",
            entidad_id=str(item.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "id_establecimiento": payload.id_establecimiento,
                "periodo": f"{payload.anio}-{payload.mes:02d}",
                "dias_con_parte": totales["dias_con_parte_enviada"],
            },
        )
        return item

    def cargar_respaldo(
        self,
        *,
        estadistica_id: int,
        content: bytes,
        filename: str | None,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        item = self._stats_repo.get_by_id(estadistica_id)
        if item is None:
            raise NotFoundError("Estadística Hotelera no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=item.id_establecimiento, current_user=current_user
        )
        self._assert_en_plazo(anio=item.anio, mes=item.mes)

        if item.respaldo_sha256 is not None:
            raise ConflictError(
                "Esta Estadística Hotelera ya cuenta con un respaldo sellado e inmutable."
            )

        fecha_periodo = date(item.anio, item.mes, 1)
        validado = validate_respaldo_file(
            content=content,
            filename=filename,
            id_establecimiento=item.id_establecimiento,
            fecha=fecha_periodo,
        )

        if self._stats_repo.exists_respaldo_sha256(
            validado.sha256
        ) or self._partes_repo.exists_respaldo_sha256(validado.sha256):
            raise ConflictError(
                "El archivo de respaldo ya fue registrado previamente en el sistema "
                "(duplicado detectado por huella criptográfica SHA-256)."
            )

        storage_key = self._storage.save(
            content=content,
            extension=validado.extension,
            subdir=f"estadisticas_est_{item.id_establecimiento}",
        )

        item.respaldo = storage_key
        item.respaldo_nombre_original = validado.nombre_original
        item.respaldo_mime_type = validado.mime_type
        item.respaldo_tamano_bytes = validado.tamano_bytes
        item.respaldo_sha256 = validado.sha256
        item.respaldo_hmac = validado.hmac_sello
        item.respaldo_metadatos = validado.metadatos

        updated = self._stats_repo.save_estadistica(item)
        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="ESTADISTICA_RESPALDO_CARGADO",
            entidad="EstadisticaHotelera",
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
        self, *, estadistica_id: int, current_user: CurrentUser
    ) -> tuple[bytes, str, str, str]:
        item = self._stats_repo.get_by_id(estadistica_id)
        if item is None:
            raise NotFoundError("Estadística Hotelera no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=item.id_establecimiento, current_user=current_user
        )
        if not item.respaldo or not item.respaldo_sha256:
            raise NotFoundError("Esta Estadística Hotelera aún no tiene respaldo adjunto.")
        stored_bytes = self._storage.read(item.respaldo)
        if stored_bytes is None:
            raise NotFoundError("El archivo de respaldo no se encuentra en el almacenamiento.")

        mime_type = item.respaldo_mime_type or "application/octet-stream"
        filename = item.respaldo_nombre_original or f"estadistica_{item.id}"
        return stored_bytes, mime_type, filename, item.respaldo_sha256

    def verificar_respaldo(
        self, *, estadistica_id: int, current_user: CurrentUser
    ) -> VerificacionRespaldoEstadisticaResponse:
        item = self._stats_repo.get_by_id(estadistica_id)
        if item is None:
            raise NotFoundError("Estadística Hotelera no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=item.id_establecimiento, current_user=current_user
        )
        if not item.respaldo or not item.respaldo_sha256 or not item.respaldo_hmac:
            raise NotFoundError("Esta Estadística Hotelera aún no tiene respaldo adjunto.")

        stored_bytes = self._storage.read(item.respaldo)
        if stored_bytes is None:
            return VerificacionRespaldoEstadisticaResponse(
                estadistica_id=item.id,
                integro=False,
                respaldo_sha256=item.respaldo_sha256,
                motivos=["El archivo de respaldo no se encuentra en el almacenamiento."],
            )

        integro, motivos = verify_respaldo_integrity(
            content=stored_bytes,
            id_establecimiento=item.id_establecimiento,
            fecha=date(item.anio, item.mes, 1),
            expected_sha256=item.respaldo_sha256,
            expected_hmac=item.respaldo_hmac,
            expected_tamano=item.respaldo_tamano_bytes or 0,
            expected_mime=item.respaldo_mime_type or "",
        )
        return VerificacionRespaldoEstadisticaResponse(
            estadistica_id=item.id,
            integro=integro,
            respaldo_sha256=item.respaldo_sha256,
            motivos=motivos,
        )

    def get_estadistica(self, *, estadistica_id: int, current_user: CurrentUser) -> Any:
        item = self._stats_repo.get_by_id(estadistica_id)
        if item is None:
            raise NotFoundError("Estadística Hotelera no encontrada.")
        self._assert_establecimiento_access(
            id_establecimiento=item.id_establecimiento, current_user=current_user
        )
        return item

    def list_estadisticas(
        self,
        *,
        current_user: CurrentUser,
        establecimiento_id: int | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[Any]:
        allowed_ids = self._authorized_establecimiento_ids(current_user)
        if establecimiento_id is not None:
            if allowed_ids is not None and establecimiento_id not in allowed_ids:
                raise AuthorizationError(
                    "No tiene autorización para consultar estadísticas de este establecimiento."
                )
            filter_ids: list[int] | None = [establecimiento_id]
        else:
            filter_ids = allowed_ids

        return self._stats_repo.list_estadisticas(
            establecimiento_ids=filter_ids,
            anio=anio,
            mes=mes,
        )
