"""Servicio de gestión de Dependientes (solo por el Gerente dueño del establecimiento)."""

from typing import Any

from app.core.enums import EstadoEstablecimientoEnum, EstadoUsuarioEnum, RolEnum
from app.core.exceptions import (
    AuthorizationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
)
from app.core.rbac import CurrentUser
from app.core.security import hash_password, mask_pii, validate_password_policy
from app.modules.auditoria.repository import AuditoriaRepositoryProtocol
from app.modules.auth.repository import AuthRepositoryProtocol
from app.modules.dependientes.repository import DependientesRepositoryProtocol
from app.modules.dependientes.schemas import DependienteCreate
from app.modules.establecimientos.repository import EstablecimientosRepositoryProtocol


class DependientesService:
    def __init__(
        self,
        dep_repo: DependientesRepositoryProtocol,
        auth_repo: AuthRepositoryProtocol,
        est_repo: EstablecimientosRepositoryProtocol,
        audit_repo: AuditoriaRepositoryProtocol,
    ):
        self._dep_repo = dep_repo
        self._auth_repo = auth_repo
        self._est_repo = est_repo
        self._audit_repo = audit_repo

    def crear_dependiente(
        self,
        *,
        payload: DependienteCreate,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        validate_password_policy(payload.password)

        est = self._est_repo.get_establecimiento(payload.id_establecimiento)
        if est is None:
            raise NotFoundError("Establecimiento no encontrado.")
        if est.estado != EstadoEstablecimientoEnum.APROBADO:
            raise BusinessRuleError(
                "Solo se pueden habilitar dependientes en establecimientos aprobados."
            )

        gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
        if gerente is None or est.id_gerentepropietario != gerente.id:
            raise AuthorizationError(
                "No puede registrar dependientes para un establecimiento que no le pertenece."
            )

        if self._auth_repo.get_by_correo(payload.correo) is not None:
            raise ConflictError("El correo electrónico ya está registrado.")
        if self._dep_repo.get_by_correo(payload.correo) is not None:
            raise ConflictError("Ya existe un dependiente con ese correo electrónico.")
        if self._dep_repo.exists_persona(
            nombres=payload.nombres,
            ap_paterno=payload.ap_paterno,
            ap_materno=payload.ap_materno,
            ci=payload.ci,
        ):
            raise ConflictError("Ya existe un dependiente con esos datos personales y CI.")

        usuario = self._auth_repo.create_usuario(
            correo=payload.correo,
            password_hash=hash_password(payload.password),
            rol=RolEnum.DEPENDIENTE,
            estado=EstadoUsuarioEnum.ACTIVO,
        )
        dependiente = self._dep_repo.create_dependiente(
            id_usuario=usuario.id,
            nombres=payload.nombres,
            ap_paterno=payload.ap_paterno,
            ap_materno=payload.ap_materno,
            ci=payload.ci,
            celular=payload.celular,
            correo=payload.correo,
            id_establecimiento=payload.id_establecimiento,
        )

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="DEPENDIENTE_HABILITADO",
            entidad="Dependiente",
            entidad_id=str(dependiente.id),
            ip_origen=ip_origen,
            detalle_sanitizado={
                "correo": mask_pii(payload.correo),
                "id_establecimiento": payload.id_establecimiento,
            },
        )
        return dependiente

    def list_dependientes(self, *, current_user: CurrentUser) -> list[Any]:
        if current_user.rol == RolEnum.ADMIN:
            return self._dep_repo.list_by_establecimientos(None)
        gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
        if gerente is None:
            raise NotFoundError("Perfil de gerente/propietario no encontrado.")
        est_ids = [e.id for e in self._est_repo.list_establecimientos(gerente_id=gerente.id)]
        return self._dep_repo.list_by_establecimientos(est_ids)

    def cambiar_estado_dependiente(
        self,
        *,
        dependiente_id: int,
        nuevo_estado: EstadoUsuarioEnum,
        current_user: CurrentUser,
        ip_origen: str | None = None,
    ) -> Any:
        if nuevo_estado not in (EstadoUsuarioEnum.ACTIVO, EstadoUsuarioEnum.SUSPENDIDO):
            raise BusinessRuleError("Solo se permite cambiar el estado a ACTIVO o SUSPENDIDO.")

        dep = self._dep_repo.get_by_id(dependiente_id)
        if dep is None:
            raise NotFoundError("Dependiente no encontrado.")

        if current_user.rol == RolEnum.GERENTE_PROPIETARIO:
            gerente = self._est_repo.get_gerente_by_usuario_id(current_user.id)
            est = self._est_repo.get_establecimiento(dep.id_establecimiento)
            if gerente is None or est is None or est.id_gerentepropietario != gerente.id:
                raise AuthorizationError("No tiene permisos sobre este dependiente.")

        usuario = self._auth_repo.get_by_id(dep.id_usuario)
        if usuario is None:
            raise NotFoundError("Usuario asociado al dependiente no encontrado.")

        usuario.estado = nuevo_estado
        self._auth_repo.save_usuario(usuario)

        self._audit_repo.registrar(
            usuario_id=current_user.id,
            accion="DEPENDIENTE_ESTADO_ACTUALIZADO",
            entidad="Dependiente",
            entidad_id=str(dep.id),
            ip_origen=ip_origen,
            detalle_sanitizado={"estado": nuevo_estado.value},
        )
        return dep
