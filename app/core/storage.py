"""Validación criptográfica, metadatos y almacenamiento seguro de respaldos (OWASP / ISO 27001)."""

import hashlib
import hmac
import re
import struct
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from app.core.config import get_settings
from app.core.exceptions import BusinessRuleError

ALLOWED_RESPALDO_TYPES: dict[str, tuple[str, ...]] = {
    "image/jpeg": (".jpg", ".jpeg"),
    "image/png": (".png",),
    "image/webp": (".webp",),
    "application/pdf": (".pdf",),
}

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._\-]")


@dataclass(slots=True)
class RespaldoValidado:
    nombre_original: str
    extension: str
    mime_type: str
    tamano_bytes: int
    sha256: str
    hmac_sello: str
    metadatos: dict[str, Any]


def sanitize_filename(filename: str | None) -> str:
    """Sanitiza el nombre original eliminando rutas (anti Path Traversal)."""
    base = Path(filename or "respaldo").name.strip()
    cleaned = _SAFE_FILENAME_RE.sub("_", base)
    return cleaned[:200] or "respaldo"


def detect_mime_from_magic_bytes(content: bytes) -> str:
    """Detecta el tipo real del archivo por sus magic bytes (OWASP File Upload)."""
    if len(content) < 8:
        raise BusinessRuleError("El archivo de respaldo está vacío o corrupto.")

    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    if content.startswith(b"%PDF-"):
        return "application/pdf"

    raise BusinessRuleError(
        "Formato de respaldo no permitido. Solo se aceptan archivos reales JPG, PNG, WEBP o PDF."
    )


def extract_safe_metadata(content: bytes, mime_type: str) -> dict[str, Any]:
    """Extrae metadatos verificables del archivo para control de integridad."""
    meta: dict[str, Any] = {
        "mime_verificado": mime_type,
        "tamano_bytes": len(content),
        "verificado_en": datetime.now(UTC).isoformat(),
    }

    if mime_type == "image/png" and len(content) >= 24 and content[12:16] == b"IHDR":
        width, height = struct.unpack(">II", content[16:24])
        meta["ancho_px"] = width
        meta["alto_px"] = height
    elif mime_type == "image/jpeg":
        meta["contiene_exif"] = b"Exif\x00\x00" in content[:65536]
    elif mime_type == "application/pdf":
        header_line = content[:16].split(b"\n", maxsplit=1)[0].decode("ascii", errors="ignore")
        meta["pdf_version"] = header_line.strip()

    return meta


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def compute_respaldo_hmac(
    *,
    id_establecimiento: int,
    fecha: date,
    sha256: str,
    tamano_bytes: int,
    mime_type: str,
) -> str:
    """Calcula sello HMAC-SHA256 que enlaza archivo y metadatos de la Parte Diaria."""
    secret = get_settings().effective_integrity_secret.encode("utf-8")
    message = (
        f"{id_establecimiento}|{fecha.isoformat()}|{sha256}|{tamano_bytes}|{mime_type}".encode()
    )
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def verify_respaldo_integrity(
    *,
    content: bytes,
    id_establecimiento: int,
    fecha: date,
    expected_sha256: str,
    expected_hmac: str,
    expected_tamano: int,
    expected_mime: str,
) -> tuple[bool, list[str]]:
    """Verifica que el archivo almacenado no haya sido alterado ni a nivel de bytes ni metadatos."""
    motivos: list[str] = []
    actual_sha256 = compute_sha256(content)
    actual_tamano = len(content)

    if not hmac.compare_digest(actual_sha256, expected_sha256):
        motivos.append("El hash SHA-256 del archivo no coincide con el registrado.")
    if actual_tamano != expected_tamano:
        motivos.append("El tamaño en bytes del archivo difiere del registrado.")

    try:
        actual_mime = detect_mime_from_magic_bytes(content)
        if actual_mime != expected_mime:
            motivos.append("La firma binaria (MIME) del archivo fue alterada.")
    except BusinessRuleError:
        motivos.append("La firma binaria del archivo ya no corresponde a un formato válido.")

    recomputed_hmac = compute_respaldo_hmac(
        id_establecimiento=id_establecimiento,
        fecha=fecha,
        sha256=actual_sha256,
        tamano_bytes=actual_tamano,
        mime_type=expected_mime,
    )
    if not hmac.compare_digest(recomputed_hmac, expected_hmac):
        motivos.append("El sello criptográfico HMAC no coincide (posible alteración de metadatos).")

    return len(motivos) == 0, motivos


def validate_respaldo_file(
    *,
    content: bytes,
    filename: str | None,
    id_establecimiento: int,
    fecha: date,
) -> RespaldoValidado:
    """Valida tamaño, magic bytes, extensión coherente, SHA-256, HMAC y metadatos."""
    settings = get_settings()
    if not content:
        raise BusinessRuleError("El archivo de respaldo no puede estar vacío.")
    if len(content) > settings.max_respaldo_bytes:
        raise BusinessRuleError(
            f"El archivo excede el tamaño máximo permitido ({settings.MAX_RESPALDO_SIZE_MB} MB)."
        )

    mime_type = detect_mime_from_magic_bytes(content)
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()
    allowed_exts = ALLOWED_RESPALDO_TYPES[mime_type]
    if ext and ext not in allowed_exts:
        raise BusinessRuleError(
            f"La extensión '{ext}' no coincide con el contenido real del archivo ({mime_type})."
        )
    final_ext = ext if ext in allowed_exts else allowed_exts[0]

    sha256 = compute_sha256(content)
    tamano = len(content)
    sello = compute_respaldo_hmac(
        id_establecimiento=id_establecimiento,
        fecha=fecha,
        sha256=sha256,
        tamano_bytes=tamano,
        mime_type=mime_type,
    )
    metadatos = extract_safe_metadata(content, mime_type)

    return RespaldoValidado(
        nombre_original=safe_name,
        extension=final_ext,
        mime_type=mime_type,
        tamano_bytes=tamano,
        sha256=sha256,
        hmac_sello=sello,
        metadatos=metadatos,
    )


class FileStorageProtocol(Protocol):
    def save(self, *, content: bytes, extension: str, subdir: str) -> str: ...
    def read(self, storage_key: str) -> bytes | None: ...
    def delete(self, storage_key: str) -> None: ...


class LocalFileStorage:
    """Almacenamiento local seguro en disco con nombres UUID (sin Path Traversal)."""

    def __init__(self, base_dir: str | None = None):
        self._base = Path(base_dir or get_settings().RESPALDOS_DIR).resolve()

    def save(self, *, content: bytes, extension: str, subdir: str) -> str:
        safe_subdir = _SAFE_FILENAME_RE.sub("_", subdir)
        target_dir = (self._base / safe_subdir).resolve()
        if not str(target_dir).startswith(str(self._base)):
            raise BusinessRuleError("Ruta de almacenamiento inválida.")
        target_dir.mkdir(parents=True, exist_ok=True)
        unique_name = f"{uuid4().hex}{extension}"
        file_path = target_dir / unique_name
        file_path.write_bytes(content)
        return f"{safe_subdir}/{unique_name}"

    def read(self, storage_key: str) -> bytes | None:
        file_path = (self._base / storage_key).resolve()
        if not str(file_path).startswith(str(self._base)) or not file_path.is_file():
            return None
        return file_path.read_bytes()

    def delete(self, storage_key: str) -> None:
        file_path = (self._base / storage_key).resolve()
        if str(file_path).startswith(str(self._base)) and file_path.is_file():
            file_path.unlink()
