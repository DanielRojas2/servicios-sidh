"""Servicio de solicitudes de acceso (GerentePropietario + Establecimiento) y revisión Admin."""

from datetime import UTC, datetime
from typing import Any

from app.core.enums import (
    EstadoEstablecimientoEnum,
    EstadoUsuarioEnum,
    RolEnum,
)
from app.core.exceptions import BusinessRuleError, ConflictError, NotFoundError
from app.core.rbac import CurrentUser
from app.core.security import hash_password, mask_pii, validate_password_policy
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.repository import AuthRepositoryProtocol
from app.modules.catalogos.repository import CatalogosRepositoryProtocol
from app.modules.catalogos.service import validate_categoria_para_tipo_establecimiento
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol
from app.modules.solicitudes.schemas import (
    SolicitudAccesoRequest,
    SolicitudAccesoResponse,
)


class SolicitudesService:
    def __init__(
        self,
        auth_repo: AuthRepositoryProtocol,
        est_repo: EstablecimientosRepositoryProtocol,
        cat_repo: CatalogosRepositoryProtocol,
        audit_repo: AuditoriaRepositoryProtocol,
    ):
        self._auth_repo = auth_repo
        self._est_repo = est_repo
        self._cat_repo = cat_repo
        self._audit_repo = audit_repo

    def registrar_solicitud(
        self, *, payload: SolicitudAccesoRequest, ip_origen: str | None = None
    ) -> SolicitudAccesoResponse:
        g = payload.gerente
        e = payload.establecimiento

        validate_password_policy(g.password)

        if self._auth_repo.get_by_correo(g.correo) is not None:
            raise ConflictError("El correo electrónico ya se encuentra registrado en el sistema.")
        if self._est_repo.get_gerente_by_correo(g.correo) is not None:
            raise ConflictError("Ya existe un gerente/propietario registrado con ese correo.")
        if self._est_repo.exists_gerente_persona(
            nombres=g.nombres,
            ap_paterno=g.ap_paterno,
            ap_materno=g.ap_materno,
            ci=g.ci,
        ):
            raise ConflictError("Ya existe un gerente/propietario con esos datos personales y CI.")
        if self._est_repo.get_establecimiento_by_nombre(e.nombre) is not None:
            raise ConflictError("Ya existe un establecimiento registrado con ese nombre.")

        categoria = self._cat_repo.get_categoria(e.id_categoria)
        tipo = self._cat_repo.get_tipo_establecimiento(e.id_tipoestablecimiento)
        if categoria is None:
            raise NotFoundError("La categoría seleccionada no existe.")
        if tipo is None:
            raise NotFoundError("El tipo de establecimiento seleccionado no existe.")

        validate_categoria_para_tipo_establecimiento(
            categoria_nombre=categoria.categoria,
            tipo_establecimiento_nombre=tipo.tipo_establecimiento,
        )

        usuario = self._auth_repo.create_usuario(
            correo=g.correo,
            password_hash=hash_password(g.password),
            rol=RolEnum.GERENTE_PROPIETARIO,
            estado=EstadoUsuarioEnum.PENDIENTE,
        )
        gerente = self._est_repo.create_gerente(
            id_usuario=usuario.id,
            nombres=g.nombres,
            ap_paterno=g.ap_paterno,
            ap_materno=g.ap_materno,
            ci=g.ci,
            celular=g.celular,
            correo=g.correo,
        )
        establecimiento = self._est_repo.create_establecimiento(
            nombre=e.nombre,
            direccion=e.direccion,
            coordenadas=e.coordenadas,
            contacto=e.contacto,
            id_categoria=e.id_categoria,
            id_tipoestablecimiento=e.id_tipoestablecimiento,
            id_gerentepropietario=gerente.id,
            estado=EstadoEstablecimientoEnum.PENDIENTE,
        )

        self._audit_repo.registrar(
            usuario_id=usuario.id,
            accion="SOLICITUD_ACCESO_CREADA",
            entidad="Establecimiento",
            entidad_id=str(establecimiento.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "correo_gerente": mask_pii(g.correo),
                "establecimiento": establecimiento.nombre,
            },
        )
        return SolicitudAccesoResponse(
            mensaje=(
                "Solicitud registrada correctamente. Un administrador del sistema revisará "
                "y habilitará su acceso."
            ),
            gerente=gerente,
            establecimiento=establecimiento,
        )

    def listar_solicitudes(
        self, *, estado: EstadoEstablecimientoEnum | None = EstadoEstablecimientoEnum.PENDIENTE
    ) -> list[Any]:
        return self._est_repo.list_establecimientos(estado=estado)

    def aprobar_solicitud(
        self,
        *,
        establecimiento_id: int,
        admin_user: CurrentUser,
        observacion: str | None = None,
        ip_origen: str | None = None,
    ) -> Any:
        est = self._est_repo.get_establecimiento(establecimiento_id)
        if est is None:
            raise NotFoundError("Solicitud de establecimiento no encontrada.")
        if est.estado == EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError("El establecimiento ya se encuentra aprobado.")

        gerente = self._est_repo.get_gerente_by_id(est.id_gerentepropietario)
        if gerente is None:
            raise NotFoundError("Gerente/propietario asociado no encontrado.")

        usuario = self._auth_repo.get_by_id(gerente.id_usuario)
        if usuario is None:
            raise NotFoundError("Usuario asociado al gerente/propietario no encontrado.")

        usuario.estado = EstadoUsuarioEnum.ACTIVO
        self._auth_repo.save_usuario(usuario)

        est.estado = EstadoEstablecimientoEnum.APROBADO
        est.observacion_revision = observacion
        est.aprobado_por = admin_user.id
        est.aprobado_en = datetime.now(UTC)
        est = self._est_repo.save_establecimiento(est)

        self._audit_repo.registrar(
            usuario_id=admin_user.id,
            accion="SOLICITUD_APROBADA",
            entidad="Establecimiento",
            entidad_id=str(est.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"gerente_usuario_id": usuario.id},
        )
        return est

    def rechazar_solicitud(
        self,
        *,
        establecimiento_id: int,
        admin_user: CurrentUser,
        observacion: str | None = None,
        ip_origen: str | None = None,
    ) -> Any:
        est = self._est_repo.get_establecimiento(establecimiento_id)
        if est is None:
            raise NotFoundError("Solicitud de establecimiento no encontrada.")
        if est.estado == EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError("No se puede rechazar un establecimiento ya aprobado.")

        gerente = self._est_repo.get_gerente_by_id(est.id_gerentepropietario)
        if gerente is not None:
            usuario = self._auth_repo.get_by_id(gerente.id_usuario)
            if usuario is not None and usuario.estado == EstadoUsuarioEnum.PENDIENTE:
                usuario.estado = EstadoUsuarioEnum.RECHAZADO
                self._auth_repo.save_usuario(usuario)

        est.estado = EstadoEstablecimientoEnum.RECHAZADO
        est.observacion_revision = observacion or "Solicitud rechazada por el administrador."
        est.aprobado_por = admin_user.id
        est.aprobado_en = datetime.now(UTC)
        est = self._est_repo.save_establecimiento(est)

        self._audit_repo.registrar(
            usuario_id=admin_user.id,
            accion="SOLICITUD_RECHAZADA",
            entidad="Establecimiento",
            entidad_id=str(est.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"observacion": est.observacion_revision},
        )
        return est
