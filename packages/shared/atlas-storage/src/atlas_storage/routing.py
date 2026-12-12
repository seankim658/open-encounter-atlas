"""Keep published objects in their own store, apart from every private one."""

from __future__ import annotations

from atlas_storage.store import ObjectStore, ServingHeaders, validate_key, validate_prefix

PUBLIC_PREFIX = "public/"


class SplitStore:
    """Send keys under public/ to the public store and every other key to the private one.

    The public store holds a published key without its public/ prefix, so
    public/ra/events/2026-11-29.parquet is served as ra/events/2026-11-29.parquet.
    Callers always use the full key.
    """

    def __init__(self, private: ObjectStore, public: ObjectStore) -> None:
        self._private = private
        self._public = public

    def get(self, key: str) -> bytes:
        store, inner = self._route(key)
        return store.get(inner)

    def put(self, key: str, data: bytes, headers: ServingHeaders | None = None) -> None:
        store, inner = self._route(key)
        store.put(inner, data, headers)

    def exists(self, key: str) -> bool:
        store, inner = self._route(key)
        return store.exists(inner)

    def delete(self, key: str) -> None:
        store, inner = self._route(key)
        store.delete(inner)

    def list_keys(self, prefix: str) -> list[str]:
        validate_prefix(prefix)
        keys = []
        if not prefix.startswith(PUBLIC_PREFIX):
            keys += self._private.list_keys(prefix)
        if prefix.startswith(PUBLIC_PREFIX):
            inner = prefix.removeprefix(PUBLIC_PREFIX)
            keys += [PUBLIC_PREFIX + key for key in self._public.list_keys(inner)]
        elif PUBLIC_PREFIX.startswith(prefix):
            keys += [PUBLIC_PREFIX + key for key in self._public.list_keys("")]
        return sorted(keys)

    def _route(self, key: str) -> tuple[ObjectStore, str]:
        validate_key(key)
        if key.startswith(PUBLIC_PREFIX):
            return self._public, key.removeprefix(PUBLIC_PREFIX)
        return self._private, key
