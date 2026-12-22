"""Repositorios Fake ultraligeros (slots=True, sin BD ni ORM) para pruebas unitarias."""

from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from typing import Any

from app.core.enums import (
    EstadoCivilEnum,
    EstadoEstablecimientoEnum,
    EstadoHabitacionEnum,
    EstadoParteDiariaEnum,
    EstadoUsuarioEnum,
    RolEnum,
    TipoMovimientoEnum,
)


@dataclass(slots=True)
class FakeUsuario:
    id: int
    correo: str
    password_hash: str
    rol: RolEnum
    estado: EstadoUsuarioEnum = EstadoUsuarioEnum.PENDIENTE
    intentos_fallidos: int = 0
    bloqueado_hasta: datetime | None = None
    ultimo_acceso: datetime | None = None
    creado_en: datetime = field(default_factory=lambda: datetime.now(UTC))
    actualizado_en: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class FakeAuditoriaEvento:
    id: int
    usuario_id: int | None
    accion: str
    entidad: str
    entidad_id: str | None = None
    ip_origen: str | None = None
    detalle_sanitizado: dict[str, Any] | None = None
    creado_en: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class FakeCategoria:
    id: int
    categoria: str


@dataclass(slots=True)
class FakeTipoEstablecimiento:
    id: int
    tipo_establecimiento: str


@dataclass(slots=True)
class FakeNacionalidad:
    id: int
    nacionalidad: str
    codificacion: str


@dataclass(slots=True)
class FakeProfesion:
    id: int
    profesion: str


@dataclass(slots=True)
class FakeTipoHabitacion:
    id: int
    tipo_habitacion: str
    descripcion: str | None = None


@dataclass(slots=True)
class FakeGerentePropietario:
    id: int
    id_usuario: int
    nombres: str
    ap_paterno: str
    ap_materno: str
    ci: str
    celular: str
    correo: str


@dataclass(slots=True)
class FakeEstablecimiento:
    id: int
    nombre: str
    direccion: str
    coordenadas: str
    contacto: str | None
    id_categoria: int
    id_tipoestablecimiento: int
    id_gerentepropietario: int
    estado: EstadoEstablecimientoEnum = EstadoEstablecimientoEnum.PENDIENTE
    observacion_revision: str | None = None
    aprobado_por: int | None = None
    aprobado_en: datetime | None = None
    creado_en: datetime = field(default_factory=lambda: datetime.now(UTC))
    gerente: FakeGerentePropietario | None = None


@dataclass(slots=True)
class FakeHabitacionEstablecimiento:
    id: int
    id_establecimiento: int
    id_tipohabitacion: int
    nro_pieza: str
    capacidad_maxima: int = 1
    ocupantes_actuales: int = 0
    estado: EstadoHabitacionEnum = EstadoHabitacionEnum.LIBRE
    descripcion: str | None = None
    tipo_habitacion: FakeTipoHabitacion | None = None


@dataclass(slots=True)
class FakeDependiente:
    id: int
    id_usuario: int
    nombres: str
    ap_paterno: str
    ap_materno: str
    ci: str
    celular: str
    correo: str
    id_establecimiento: int


@dataclass(slots=True)
class FakeParteDiariaDetalle:
    id: int
    id_partediaria: int
    tipo_movimiento: TipoMovimientoEnum
    nombre_completo: str
    hora_movimiento: time | None = None
    procedencia: str | None = None
    nro_ci_pasaporte: str | None = None
    edad: int | None = None
    estado_civil: EstadoCivilEnum | None = None
    id_habitacionestablecimiento: int | None = None
    id_nacionalidad: int | None = None
    id_profesion: int | None = None
    registrado_por: int | None = None
    creado_en: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(slots=True)
class FakeParteDiaria:
    id: int
    id_establecimiento: int
    fecha: date
    sin_movimiento: bool
    registrado_por: int
    estado: EstadoParteDiariaEnum = EstadoParteDiariaEnum.ENVIADA
    version: int = 1
    observaciones: str | None = None
    enviada_en: datetime | None = None
    respaldo: str | None = None
    respaldo_nombre_original: str | None = None
    respaldo_mime_type: str | None = None
    respaldo_tamano_bytes: int | None = None
    respaldo_sha256: str | None = None
    respaldo_hmac: str | None = None
    respaldo_metadatos: dict[str, Any] | None = None
    creado_en: datetime = field(default_factory=lambda: datetime.now(UTC))
    actualizado_en: datetime = field(default_factory=lambda: datetime.now(UTC))
    detalles: list[FakeParteDiariaDetalle] = field(default_factory=list)


@dataclass(slots=True)
class FakeEstadisticaHotelera:
    id: int
    id_establecimiento: int
    anio: int
    mes: int
    ciudad: str
    empleados_permanentes: int
    empleados_eventuales: int
    total_empleados: int
    total_habitaciones: int
    total_plazas_camas: int
    total_ingresos_nacionales: int
    total_permanencias_nacionales: int
    total_ingresos_extranjeros: int
    total_permanencias_extranjeros: int
    datos_calculados: dict[str, Any]
    registrado_por: int
    observaciones: str | None = None
    respaldo: str | None = None
    respaldo_nombre_original: str | None = None
    respaldo_mime_type: str | None = None
    respaldo_tamano_bytes: int | None = None
    respaldo_sha256: str | None = None
    respaldo_hmac: str | None = None
    respaldo_metadatos: dict[str, Any] | None = None
    creado_en: datetime = field(default_factory=lambda: datetime.now(UTC))
    actualizado_en: datetime = field(default_factory=lambda: datetime.now(UTC))


class FakeAuditoriaRepository:
    __slots__ = ("eventos", "_seq")

    def __init__(self) -> None:
        self.eventos: list[FakeAuditoriaEvento] = []
        self._seq = 0

    def registrar(
        self,
        *,
        usuario_id: int | None,
        accion: str,
        entidad: str,
        entidad_id: str | None = None,
        ip_origen: str | None = None,
        detalle_sanitizado: dict[str, Any] | None = None,
    ) -> FakeAuditoriaEvento:
        self._seq += 1
        ev = FakeAuditoriaEvento(
            id=self._seq,
            usuario_id=usuario_id,
            accion=accion,
            entidad=entidad,
            entidad_id=entidad_id,
            ip_origen=ip_origen,
            detalle_sanitizado=detalle_sanitizado,
        )
        self.eventos.append(ev)
        return ev

    def listar(self, *, limit: int = 100, offset: int = 0) -> list[FakeAuditoriaEvento]:
        return list(reversed(self.eventos))[offset : offset + limit]


class FakeAuthRepository:
    __slots__ = ("usuarios", "revoked_jtis", "_seq")

    def __init__(self) -> None:
        self.usuarios: dict[int, FakeUsuario] = {}
        self.revoked_jtis: set[str] = set()
        self._seq = 0

    def get_by_id(self, user_id: int) -> FakeUsuario | None:
        return self.usuarios.get(user_id)

    def get_by_correo(self, correo: str) -> FakeUsuario | None:
        target = correo.lower().strip()
        for u in self.usuarios.values():
            if u.correo == target:
                return u
        return None

    def create_usuario(
        self,
        *,
        correo: str,
        password_hash: str,
        rol: RolEnum,
        estado: EstadoUsuarioEnum,
    ) -> FakeUsuario:
        self._seq += 1
        u = FakeUsuario(
            id=self._seq,
            correo=correo.lower().strip(),
            password_hash=password_hash,
            rol=rol,
            estado=estado,
        )
        self.usuarios[u.id] = u
        return u

    def save_usuario(self, usuario: FakeUsuario) -> FakeUsuario:
        usuario.actualizado_en = datetime.now(UTC)
        self.usuarios[usuario.id] = usuario
        return usuario

    def revoke_token(self, *, jti: str, expira_en: datetime) -> None:
        _ = expira_en
        self.revoked_jtis.add(jti)

    def is_token_revoked(self, jti: str) -> bool:
        return jti in self.revoked_jtis


class FakeCatalogosRepository:
    __slots__ = (
        "categorias",
        "tipos_est",
        "nacionalidades",
        "profesiones",
        "tipos_hab",
        "_seq_nac",
        "_seq_prof",
        "_seq_th",
    )

    def __init__(self) -> None:
        self.categorias: dict[int, FakeCategoria] = {
            1: FakeCategoria(1, "5 estrellas"),
            2: FakeCategoria(2, "4 estrellas"),
            3: FakeCategoria(3, "3 estrellas"),
            4: FakeCategoria(4, "2 estrellas"),
            5: FakeCategoria(5, "1 estrella"),
            6: FakeCategoria(6, "A"),
            7: FakeCategoria(7, "B"),
        }
        self.tipos_est: dict[int, FakeTipoEstablecimiento] = {
            1: FakeTipoEstablecimiento(1, "Hotel"),
            2: FakeTipoEstablecimiento(2, "Apart Hotel"),
            3: FakeTipoEstablecimiento(3, "Hostal"),
            4: FakeTipoEstablecimiento(4, "Residencial"),
            5: FakeTipoEstablecimiento(5, "Alojamiento"),
        }
        self.nacionalidades: dict[int, FakeNacionalidad] = {
            1: FakeNacionalidad(1, "Bolivia", "BOL"),
            2: FakeNacionalidad(2, "Argentina", "ARG"),
            3: FakeNacionalidad(3, "Perú", "PER"),
        }
        self.profesiones: dict[int, FakeProfesion] = {
            1: FakeProfesion(1, "Estudiante"),
            2: FakeProfesion(2, "Ingeniero"),
        }
        self.tipos_hab: dict[int, FakeTipoHabitacion] = {
            1: FakeTipoHabitacion(1, "Simple", "Cama individual"),
            2: FakeTipoHabitacion(2, "Matrimonial", "Cama doble"),
        }
        self._seq_nac = 3
        self._seq_prof = 2
        self._seq_th = 2

    def list_categorias(self) -> list[FakeCategoria]:
        return list(self.categorias.values())

    def get_categoria(self, categoria_id: int) -> FakeCategoria | None:
        return self.categorias.get(categoria_id)

    def list_tipos_establecimiento(self) -> list[FakeTipoEstablecimiento]:
        return list(self.tipos_est.values())

    def get_tipo_establecimiento(self, tipo_id: int) -> FakeTipoEstablecimiento | None:
        return self.tipos_est.get(tipo_id)

    def list_nacionalidades(self) -> list[FakeNacionalidad]:
        return list(self.nacionalidades.values())

    def get_nacionalidad(self, nacionalidad_id: int) -> FakeNacionalidad | None:
        return self.nacionalidades.get(nacionalidad_id)

    def get_nacionalidad_by_nombre_or_code(
        self, nombre: str, codificacion: str
    ) -> FakeNacionalidad | None:
        n_low = nombre.lower()
        c_up = codificacion.upper()
        for item in self.nacionalidades.values():
            if item.nacionalidad.lower() == n_low or item.codificacion.upper() == c_up:
                return item
        return None

    def create_nacionalidad(self, *, nacionalidad: str, codificacion: str) -> FakeNacionalidad:
        self._seq_nac += 1
        item = FakeNacionalidad(self._seq_nac, nacionalidad, codificacion.upper())
        self.nacionalidades[item.id] = item
        return item

    def list_profesiones(self) -> list[FakeProfesion]:
        return list(self.profesiones.values())

    def get_profesion(self, profesion_id: int) -> FakeProfesion | None:
        return self.profesiones.get(profesion_id)

    def get_profesion_by_nombre(self, profesion: str) -> FakeProfesion | None:
        p_low = profesion.lower()
        for item in self.profesiones.values():
            if item.profesion.lower() == p_low:
                return item
        return None

    def create_profesion(self, *, profesion: str) -> FakeProfesion:
        self._seq_prof += 1
        item = FakeProfesion(self._seq_prof, profesion)
        self.profesiones[item.id] = item
        return item

    def list_tipos_habitacion(self) -> list[FakeTipoHabitacion]:
        return list(self.tipos_hab.values())

    def get_tipo_habitacion(self, tipo_id: int) -> FakeTipoHabitacion | None:
        return self.tipos_hab.get(tipo_id)

    def get_tipo_habitacion_by_nombre(self, tipo_habitacion: str) -> FakeTipoHabitacion | None:
        t_low = tipo_habitacion.lower()
        for item in self.tipos_hab.values():
            if item.tipo_habitacion.lower() == t_low:
                return item
        return None

    def create_tipo_habitacion(
        self, *, tipo_habitacion: str, descripcion: str | None
    ) -> FakeTipoHabitacion:
        self._seq_th += 1
        item = FakeTipoHabitacion(self._seq_th, tipo_habitacion, descripcion)
        self.tipos_hab[item.id] = item
        return item


class FakeEstablecimientosRepository:
    __slots__ = ("gerentes", "establecimientos", "_seq_g", "_seq_e")

    def __init__(self) -> None:
        self.gerentes: dict[int, FakeGerentePropietario] = {}
        self.establecimientos: dict[int, FakeEstablecimiento] = {}
        self._seq_g = 0
        self._seq_e = 0

    def get_gerente_by_id(self, gerente_id: int) -> FakeGerentePropietario | None:
        return self.gerentes.get(gerente_id)

    def get_gerente_by_usuario_id(self, usuario_id: int) -> FakeGerentePropietario | None:
        for g in self.gerentes.values():
            if g.id_usuario == usuario_id:
                return g
        return None

    def get_gerente_by_correo(self, correo: str) -> FakeGerentePropietario | None:
        target = correo.lower().strip()
        for g in self.gerentes.values():
            if g.correo == target:
                return g
        return None

    def exists_gerente_persona(
        self, *, nombres: str, ap_paterno: str, ap_materno: str, ci: str
    ) -> bool:
        for g in self.gerentes.values():
            if (
                g.nombres.lower() == nombres.lower().strip()
                and g.ap_paterno.lower() == ap_paterno.lower().strip()
                and g.ap_materno.lower() == ap_materno.lower().strip()
                and g.ci == ci.strip()
            ):
                return True
        return False

    def create_gerente(
        self,
        *,
        id_usuario: int,
        nombres: str,
        ap_paterno: str,
        ap_materno: str,
        ci: str,
        celular: str,
        correo: str,
    ) -> FakeGerentePropietario:
        self._seq_g += 1
        g = FakeGerentePropietario(
            id=self._seq_g,
            id_usuario=id_usuario,
            nombres=nombres.strip(),
            ap_paterno=ap_paterno.strip(),
            ap_materno=ap_materno.strip(),
            ci=ci.strip(),
            celular=celular.strip(),
            correo=correo.lower().strip(),
        )
        self.gerentes[g.id] = g
        return g

    def get_establecimiento(self, establecimiento_id: int) -> FakeEstablecimiento | None:
        return self.establecimientos.get(establecimiento_id)

    def get_establecimiento_by_nombre(self, nombre: str) -> FakeEstablecimiento | None:
        target = nombre.lower().strip()
        for e in self.establecimientos.values():
            if e.nombre.lower() == target:
                return e
        return None

    def create_establecimiento(
        self,
        *,
        nombre: str,
        direccion: str,
        coordenadas: str,
        contacto: str | None,
        id_categoria: int,
        id_tipoestablecimiento: int,
        id_gerentepropietario: int,
        estado: EstadoEstablecimientoEnum = EstadoEstablecimientoEnum.PENDIENTE,
    ) -> FakeEstablecimiento:
        self._seq_e += 1
        e = FakeEstablecimiento(
            id=self._seq_e,
            nombre=nombre.strip(),
            direccion=direccion.strip(),
            coordenadas=coordenadas.strip(),
            contacto=contacto.strip() if contacto else None,
            id_categoria=id_categoria,
            id_tipoestablecimiento=id_tipoestablecimiento,
            id_gerentepropietario=id_gerentepropietario,
            estado=estado,
            gerente=self.gerentes.get(id_gerentepropietario),
        )
        self.establecimientos[e.id] = e
        return e

    def save_establecimiento(self, establecimiento: FakeEstablecimiento) -> FakeEstablecimiento:
        self.establecimientos[establecimiento.id] = establecimiento
        return establecimiento

    def list_establecimientos(
        self,
        *,
        estado: EstadoEstablecimientoEnum | None = None,
        gerente_id: int | None = None,
    ) -> list[FakeEstablecimiento]:
        res = list(self.establecimientos.values())
        if estado is not None:
            res = [e for e in res if e.estado == estado]
        if gerente_id is not None:
            res = [e for e in res if e.id_gerentepropietario == gerente_id]
        return res


class FakeHabitacionesRepository:
    __slots__ = ("hab_est", "_cat_repo", "_seq_he")

    def __init__(self, cat_repo: FakeCatalogosRepository) -> None:
        self.hab_est: dict[int, FakeHabitacionEstablecimiento] = {}
        self._cat_repo = cat_repo
        self._seq_he = 0

    def get_habitacion_establecimiento(
        self, hab_est_id: int
    ) -> FakeHabitacionEstablecimiento | None:
        return self.hab_est.get(hab_est_id)

    def exists_nro_pieza(
        self, *, id_establecimiento: int, nro_pieza: str, exclude_id: int | None = None
    ) -> bool:
        target = nro_pieza.lower().strip()
        return any(
            he.id_establecimiento == id_establecimiento
            and he.nro_pieza.lower() == target
            and (exclude_id is None or he.id != exclude_id)
            for he in self.hab_est.values()
        )

    def create_habitacion_establecimiento(
        self,
        *,
        id_establecimiento: int,
        id_tipohabitacion: int,
        nro_pieza: str,
        capacidad_maxima: int = 1,
        descripcion: str | None = None,
    ) -> FakeHabitacionEstablecimiento:
        self._seq_he += 1
        he = FakeHabitacionEstablecimiento(
            id=self._seq_he,
            id_establecimiento=id_establecimiento,
            id_tipohabitacion=id_tipohabitacion,
            nro_pieza=nro_pieza.strip(),
            capacidad_maxima=capacidad_maxima,
            ocupantes_actuales=0,
            estado=EstadoHabitacionEnum.LIBRE,
            descripcion=descripcion.strip() if descripcion else None,
            tipo_habitacion=self._cat_repo.get_tipo_habitacion(id_tipohabitacion),
        )
        self.hab_est[he.id] = he
        return he

    def create_lote(
        self,
        *,
        id_establecimiento: int,
        id_tipohabitacion: int,
        nros_pieza: list[str],
        capacidad_maxima: int = 1,
        descripcion: str | None = None,
    ) -> list[FakeHabitacionEstablecimiento]:
        return [
            self.create_habitacion_establecimiento(
                id_establecimiento=id_establecimiento,
                id_tipohabitacion=id_tipohabitacion,
                nro_pieza=nro,
                capacidad_maxima=capacidad_maxima,
                descripcion=descripcion,
            )
            for nro in nros_pieza
        ]

    def save_habitacion_establecimiento(
        self, hab_est: FakeHabitacionEstablecimiento
    ) -> FakeHabitacionEstablecimiento:
        hab_est.tipo_habitacion = self._cat_repo.get_tipo_habitacion(hab_est.id_tipohabitacion)
        self.hab_est[hab_est.id] = hab_est
        return hab_est

    def delete_habitacion_establecimiento(self, hab_est: FakeHabitacionEstablecimiento) -> None:
        self.hab_est.pop(hab_est.id, None)

    def list_by_establecimiento(
        self, id_establecimiento: int, *, estado: EstadoHabitacionEnum | None = None
    ) -> list[FakeHabitacionEstablecimiento]:
        res = [he for he in self.hab_est.values() if he.id_establecimiento == id_establecimiento]
        if estado is not None:
            res = [he for he in res if he.estado == estado]
        return sorted(res, key=lambda x: (x.nro_pieza, x.id))


class FakeDependientesRepository:
    __slots__ = ("dependientes", "_seq")

    def __init__(self) -> None:
        self.dependientes: dict[int, FakeDependiente] = {}
        self._seq = 0

    def get_by_id(self, dependiente_id: int) -> FakeDependiente | None:
        return self.dependientes.get(dependiente_id)

    def get_by_usuario_id(self, usuario_id: int) -> FakeDependiente | None:
        for d in self.dependientes.values():
            if d.id_usuario == usuario_id:
                return d
        return None

    def get_by_correo(self, correo: str) -> FakeDependiente | None:
        target = correo.lower().strip()
        for d in self.dependientes.values():
            if d.correo == target:
                return d
        return None

    def exists_persona(self, *, nombres: str, ap_paterno: str, ap_materno: str, ci: str) -> bool:
        for d in self.dependientes.values():
            if (
                d.nombres.lower() == nombres.lower().strip()
                and d.ap_paterno.lower() == ap_paterno.lower().strip()
                and d.ap_materno.lower() == ap_materno.lower().strip()
                and d.ci == ci.strip()
            ):
                return True
        return False

    def create_dependiente(
        self,
        *,
        id_usuario: int,
        nombres: str,
        ap_paterno: str,
        ap_materno: str,
        ci: str,
        celular: str,
        correo: str,
        id_establecimiento: int,
    ) -> FakeDependiente:
        self._seq += 1
        dep = FakeDependiente(
            id=self._seq,
            id_usuario=id_usuario,
            nombres=nombres.strip(),
            ap_paterno=ap_paterno.strip(),
            ap_materno=ap_materno.strip(),
            ci=ci.strip(),
            celular=celular.strip(),
            correo=correo.lower().strip(),
            id_establecimiento=id_establecimiento,
        )
        self.dependientes[dep.id] = dep
        return dep

    def list_by_establecimientos(
        self, establecimiento_ids: list[int] | None = None
    ) -> list[FakeDependiente]:
        if establecimiento_ids is None:
            return list(self.dependientes.values())
        allowed = set(establecimiento_ids)
        return [d for d in self.dependientes.values() if d.id_establecimiento in allowed]


class FakeFileStorage:
    """Almacenamiento de respaldos en memoria (sin disco, optimizado para pruebas)."""

    __slots__ = ("files", "_seq")

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self._seq = 0

    def save(self, *, content: bytes, extension: str, subdir: str) -> str:
        self._seq += 1
        key = f"{subdir}/fake_{self._seq}{extension}"
        self.files[key] = content
        return key

    def read(self, storage_key: str) -> bytes | None:
        return self.files.get(storage_key)

    def delete(self, storage_key: str) -> None:
        self.files.pop(storage_key, None)


class FakePartesDiariasRepository:
    __slots__ = ("partes", "_seq_p", "_seq_d")

    def __init__(self) -> None:
        self.partes: dict[int, FakeParteDiaria] = {}
        self._seq_p = 0
        self._seq_d = 0

    def get_by_id(self, parte_id: int) -> FakeParteDiaria | None:
        return self.partes.get(parte_id)

    def get_by_establecimiento_y_fecha(
        self, *, id_establecimiento: int, fecha: date
    ) -> FakeParteDiaria | None:
        for p in self.partes.values():
            if p.id_establecimiento == id_establecimiento and p.fecha == fecha:
                return p
        return None

    def get_latest_parte(
        self, id_establecimiento: int, *, solo_enviadas: bool = False
    ) -> FakeParteDiaria | None:
        partes_est = [
            p
            for p in self.partes.values()
            if p.id_establecimiento == id_establecimiento
            and (not solo_enviadas or p.estado == EstadoParteDiariaEnum.ENVIADA)
        ]
        if not partes_est:
            return None
        return max(partes_est, key=lambda p: (p.fecha, p.id))

    def exists_respaldo_sha256(self, sha256: str) -> bool:
        return any(p.respaldo_sha256 == sha256 for p in self.partes.values())

    def create_parte_con_detalles(
        self,
        *,
        id_establecimiento: int,
        fecha: date,
        sin_movimiento: bool,
        observaciones: str | None,
        registrado_por: int,
        detalles_data: list[dict[str, Any]],
        estado: EstadoParteDiariaEnum = EstadoParteDiariaEnum.ENVIADA,
        enviada_en: datetime | None = None,
    ) -> FakeParteDiaria:
        self._seq_p += 1
        detalles: list[FakeParteDiariaDetalle] = []
        for item in detalles_data:
            self._seq_d += 1
            detalles.append(
                FakeParteDiariaDetalle(
                    id=self._seq_d,
                    id_partediaria=self._seq_p,
                    **item,
                )
            )
        p = FakeParteDiaria(
            id=self._seq_p,
            id_establecimiento=id_establecimiento,
            fecha=fecha,
            estado=estado,
            version=1,
            sin_movimiento=sin_movimiento,
            observaciones=observaciones,
            enviada_en=enviada_en,
            registrado_por=registrado_por,
            detalles=detalles,
        )
        self.partes[p.id] = p
        return p

    def add_detalle(
        self, *, parte: FakeParteDiaria, detalle_data: dict[str, Any]
    ) -> FakeParteDiaria:
        self._seq_d += 1
        parte.detalles.append(
            FakeParteDiariaDetalle(
                id=self._seq_d,
                id_partediaria=parte.id,
                **detalle_data,
            )
        )
        parte.version += 1
        parte.actualizado_en = datetime.now(UTC)
        self.partes[parte.id] = parte
        return parte

    def remove_detalle(self, *, parte: FakeParteDiaria, detalle_id: int) -> bool:
        idx = next((i for i, d in enumerate(parte.detalles) if d.id == detalle_id), None)
        if idx is None:
            return False
        parte.detalles.pop(idx)
        parte.version += 1
        parte.actualizado_en = datetime.now(UTC)
        self.partes[parte.id] = parte
        return True

    def save_parte(self, parte: FakeParteDiaria) -> FakeParteDiaria:
        parte.actualizado_en = datetime.now(UTC)
        self.partes[parte.id] = parte
        return parte

    def list_partes(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        fecha: date | None = None,
        sin_movimiento: bool | None = None,
        estado: EstadoParteDiariaEnum | None = None,
    ) -> list[FakeParteDiaria]:
        res = list(self.partes.values())
        if establecimiento_ids is not None:
            allowed = set(establecimiento_ids)
            res = [p for p in res if p.id_establecimiento in allowed]
        if fecha is not None:
            res = [p for p in res if p.fecha == fecha]
        if sin_movimiento is not None:
            res = [p for p in res if p.sin_movimiento == sin_movimiento]
        if estado is not None:
            res = [p for p in res if p.estado == estado]
        return res


class FakeEstadisticasRepository:
    __slots__ = ("items", "_seq")

    def __init__(self) -> None:
        self.items: dict[int, FakeEstadisticaHotelera] = {}
        self._seq = 0

    def get_by_id(self, estadistica_id: int) -> FakeEstadisticaHotelera | None:
        return self.items.get(estadistica_id)

    def get_by_establecimiento_y_periodo(
        self, *, id_establecimiento: int, anio: int, mes: int
    ) -> FakeEstadisticaHotelera | None:
        for item in self.items.values():
            if (
                item.id_establecimiento == id_establecimiento
                and item.anio == anio
                and item.mes == mes
            ):
                return item
        return None

    def exists_respaldo_sha256(self, sha256: str) -> bool:
        return any(item.respaldo_sha256 == sha256 for item in self.items.values())

    def create_estadistica(self, **kwargs: Any) -> FakeEstadisticaHotelera:
        self._seq += 1
        item = FakeEstadisticaHotelera(id=self._seq, **kwargs)
        self.items[item.id] = item
        return item

    def save_estadistica(self, estadistica: FakeEstadisticaHotelera) -> FakeEstadisticaHotelera:
        estadistica.actualizado_en = datetime.now(UTC)
        self.items[estadistica.id] = estadistica
        return estadistica

    def list_estadisticas(
        self,
        *,
        establecimiento_ids: list[int] | None = None,
        anio: int | None = None,
        mes: int | None = None,
    ) -> list[FakeEstadisticaHotelera]:
        res = list(self.items.values())
        if establecimiento_ids is not None:
            allowed = set(establecimiento_ids)
            res = [i for i in res if i.id_establecimiento in allowed]
        if anio is not None:
            res = [i for i in res if i.anio == anio]
        if mes is not None:
            res = [i for i in res if i.mes == mes]
        return sorted(res, key=lambda i: (i.anio, i.mes, i.id), reverse=True)
