"""A fault-tolerant memcache helper using a shared, thread-safe client pool.

Every helper swallows memcache failures (logging them) so that a cache outage
never breaks the caller.  Reads return a default and writes return ``False``.
"""

import functools
import hashlib
import json
import os
import time
from collections.abc import Callable
from typing import Any

from pymemcache.client.base import PooledClient
from pymemcache.exceptions import MemcacheError

from pyiem.envvars import EnvVars
from pyiem.util import LOG

DEFAULT_SERVER = "iem-memcached:11211"
# memcached limits keys to 250 bytes
MAX_KEY_LENGTH = 200
# After a failure, skip memcache for this many seconds to avoid stalls
BACKOFF_SECONDS = 5.0
_FLAG_BYTES = 0
_FLAG_STR = 1
_FLAG_JSON = 2
_state = {"down_until": 0.0}


class _Serde:
    """Store bytes and str natively, anything else as JSON."""

    @staticmethod
    def serialize(key, value):
        """Convert to bytes and a flag."""
        if isinstance(value, bytes):
            return value, _FLAG_BYTES
        if isinstance(value, str):
            return value.encode("utf-8"), _FLAG_STR
        return json.dumps(value).encode("utf-8"), _FLAG_JSON

    @staticmethod
    def deserialize(key, value, flags):
        """Convert back from bytes."""
        if flags == _FLAG_STR:
            return value.decode("utf-8")
        if flags == _FLAG_JSON:
            return json.loads(value)
        return value


@functools.cache
def get_memcache_client() -> PooledClient:
    """Return the singleton thread-safe client, created on first use.

    The server is read from the ``PYIEM_MEMCACHED_SERVER`` environment
    variable as ``host:port``.  Construction is lazy, so no connection is made
    until the first command.
    """
    server = os.getenv(EnvVars.PYIEM_MEMCACHED_SERVER, DEFAULT_SERVER)
    host, _, port = server.partition(":")
    return PooledClient(
        (host, int(port or 11211)),
        default_noreply=False,
        connect_timeout=1,
        timeout=1,
        serde=_Serde(),
        max_pool_size=16,
    )


def make_key(*parts: Any, prefix: str = "pyiem") -> str:
    """Build a valid memcache key, hashing when too long or unsafe."""
    key = ":".join([prefix, *[str(p) for p in parts]])
    key_bytes = key.encode("utf-8")
    if len(key_bytes) <= MAX_KEY_LENGTH and all(
        32 < ord(c) < 127 for c in key
    ):
        return key

    digest = hashlib.sha1(key_bytes).hexdigest()  # noqa: S324
    hashed_key = f"{prefix}:sha1:{digest}"
    if len(hashed_key.encode("utf-8")) > MAX_KEY_LENGTH or any(
        not 32 < ord(c) < 127 for c in hashed_key
    ):
        return f"pyiem:sha1:{digest}"
    return hashed_key


def _cmd(name: str, *args, default=None, **kwargs):
    """Run a client command, returning default on any memcache failure."""
    if time.monotonic() < _state["down_until"]:
        return default
    try:
        return getattr(get_memcache_client(), name)(*args, **kwargs)
    except (MemcacheError, OSError, RuntimeError, ValueError) as exp:
        _state["down_until"] = time.monotonic() + BACKOFF_SECONDS
        LOG.warning("Memcache %s failed: %s", name, exp)
        return default


def get_memcache_value(key: str, default: Any = None) -> Any:
    """Return the value for the key, or default if missing or on failure."""
    res = _cmd("get", key, default=default)
    return default if res is None else res


def get_memcache_values(keys: list[str]) -> dict[str, Any]:
    """Return a dict of the keys found (empty on failure)."""
    if not keys:
        return {}
    return _cmd("get_many", keys, default={})


def set_memcache_value(key: str, value: Any, expire: int = 0) -> bool:
    """Set the value for the key.

    Args:
      key: The key to set.
      value: bytes, str, or any JSON serializable object.
      expire: Expiration time in seconds. 0 means no expiration.

    Returns:
      True if stored.
    """
    return bool(_cmd("set", key, value, expire=expire, default=False))


def set_memcache_values(values: dict[str, Any], expire: int = 0) -> bool:
    """Set many values at once, returning True if all were stored."""
    if not values:
        return True
    failed = _cmd("set_many", values, expire=expire, default=list(values))
    return not failed


def add_memcache_value(key: str, value: Any, expire: int = 0) -> bool:
    """Set the value only if the key does not exist. True if stored."""
    return bool(_cmd("add", key, value, expire=expire, default=False))


def delete_memcache_value(key: str) -> bool:
    """Delete the key, returning True if it existed and was removed."""
    return bool(_cmd("delete", key, default=False))


def touch_memcache_value(key: str, expire: int = 0) -> bool:
    """Update the expiration of an existing key. True if it existed."""
    return bool(_cmd("touch", key, expire=expire, default=False))


def incr_memcache_value(
    key: str, delta: int = 1, expire: int = 0, initial: int = 0
) -> int | None:
    """Atomically increment a counter, creating it if necessary.

    If the key is missing it is created with ``initial + delta``.

    Returns:
      The new value or None on failure.
    """
    for _ in range(3):
        res = _cmd("incr", key, delta)
        if res is not None:
            return res
        if time.monotonic() < _state["down_until"]:
            return None
        if _cmd("add", key, str(initial + delta), expire=expire):
            return initial + delta
        # Lost a creation race (or failed), try incr again
    return None


def decr_memcache_value(key: str, delta: int = 1) -> int | None:
    """Atomically decrement an existing counter, never below zero.

    Returns:
      The new value, or None if the key is missing or on failure.
    """
    return _cmd("decr", key, delta)


def get_or_set_memcache_value(
    key: str, factory: Callable[[], Any], expire: int = 0
) -> Any:
    """Return the cached value, otherwise compute, store, and return it."""
    res = get_memcache_value(key)
    if res is not None:
        return res
    res = factory()
    if res is not None:
        set_memcache_value(key, res, expire=expire)
    return res


def memcached(expire: int = 3600, prefix: str = "pyiem") -> Callable:
    """Decorator caching a function's JSON-serializable result."""

    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            key = make_key(
                func.__module__,
                func.__qualname__,
                repr(args),
                repr(sorted(kwargs.items())),
                prefix=prefix,
            )
            return get_or_set_memcache_value(
                key, lambda: func(*args, **kwargs), expire
            )

        return wrapper

    return decorator
