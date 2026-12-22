"""Caché ligera en memoria con TTL, cota de memoria e invalidación por clave.

Permite acelerar lecturas frecuentes de borradores colaborativos manteniendo
persistencia real en PostgreSQL y consistencia inmediata entre múltiples dependientes.
"""

import threading
import time
from collections import OrderedDict
from typing import Any, Protocol


class CacheProtocol(Protocol):
    def get(self, key: str) -> Any | None: ...
    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None: ...
    def delete(self, key: str) -> None: ...
    def clear(self) -> None: ...


class InMemoryTTLCache:
    """Caché thread-safe con expiración TTL y política LRU acotada en memoria."""

    def __init__(self, max_entries: int = 256):
        self._max_entries = max_entries
        self._store: OrderedDict[str, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            expires_at, value = entry
            if expires_at < now:
                self._store.pop(key, None)
                return None
            self._store.move_to_end(key)
            return value

    def set(self, key: str, value: Any, ttl_seconds: int = 300) -> None:
        expires_at = time.monotonic() + ttl_seconds
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            self._store[key] = (expires_at, value)
            while len(self._store) > self._max_entries:
                self._store.popitem(last=False)

    def delete(self, key: str) -> None:
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._store.clear()


_draft_cache = InMemoryTTLCache(max_entries=256)


def get_draft_cache() -> CacheProtocol:
    """Devuelve la instancia compartida de caché de borradores."""
    return _draft_cache
