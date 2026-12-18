"""Test pyiem.memcache."""

import os
import random
from unittest import mock

import pytest
from pymemcache.exceptions import MemcacheUnexpectedCloseError

from pyiem import memcache

requires_memcache = pytest.mark.skipif(
    os.getenv("MEMCACHE_AVAILABLE") != "YES",
    reason="requires a running memcached service",
)


@pytest.fixture
def key():
    """A random key so tests do not collide."""
    memcache._state["down_until"] = 0.0
    return memcache.make_key("test", random.random())


def test_make_key():
    """Test key sanitation."""
    assert memcache.make_key("a", 1) == "pyiem:a:1"
    assert memcache.make_key("has space") != "pyiem:has space"
    long_key = memcache.make_key("x" * 500)
    assert len(long_key) < 250
    unicode_key = memcache.make_key("café")
    assert unicode_key.isascii()
    assert memcache.get_memcache_client().check_key(unicode_key)
    awkward_prefix_key = memcache.make_key("café", prefix="é" * 300)
    assert awkward_prefix_key.isascii()
    assert memcache.get_memcache_client().check_key(awkward_prefix_key)
    for prefix in ("has whitespace", "x" * 220):
        key = memcache.make_key("part", prefix=prefix)
        assert len(key.encode("utf-8")) <= 250
        assert memcache.get_memcache_client().check_key(key)


def test_memcached_decorator_unicode_argument():
    """Decorated string arguments produce valid memcached keys."""
    client = memcache.get_memcache_client()
    captured = []

    def get_or_set(key, factory, expire):
        captured.append(key)
        return factory()

    with mock.patch.object(memcache, "get_or_set_memcache_value", get_or_set):

        @memcache.memcached()
        def greet(name):
            return f"Hello {name}"

        assert greet("café") == "Hello café"

    assert len(captured) == 1
    assert captured[0].isascii()
    assert client.check_key(captured[0])


def test_serde():
    """Test round trips."""
    serde = memcache._Serde
    for val in [b"x", "x", {"a": [1]}]:
        data, flag = serde.serialize("k", val)
        assert serde.deserialize("k", data, flag) == val


def test_failure_backoff():
    """Failures return defaults and trigger a backoff, no server needed."""
    memcache._state["down_until"] = 0.0
    client = mock.Mock()
    client.get.side_effect = MemcacheUnexpectedCloseError()
    with mock.patch.object(memcache, "get_memcache_client", lambda: client):
        assert memcache.get_memcache_value("a", 5) == 5
        assert memcache.set_memcache_value("a", "b") is False
        assert memcache.incr_memcache_value("a") is None
    assert client.get.call_count == 1
    assert client.set.call_count == 0
    memcache._state["down_until"] = 0.0


def test_pool_acquisition_failure_uses_operation_defaults():
    """Pool exhaustion returns each operation's normal failure default."""
    memcache._state["down_until"] = 0.0
    client = mock.Mock()
    client.get.side_effect = RuntimeError("Too many objects")
    client.set.side_effect = RuntimeError("Too many objects")
    with mock.patch.object(memcache, "get_memcache_client", lambda: client):
        assert memcache.get_memcache_value("a", "missing") == "missing"
        memcache._state["down_until"] = 0.0
        assert memcache.set_memcache_value("a", "value") is False
    assert client.get.call_count == 1
    assert client.set.call_count == 1
    memcache._state["down_until"] = 0.0


def test_empty_bulk():
    """Empty bulk requests short circuit without touching the client."""
    with mock.patch.object(memcache, "get_memcache_client") as client:
        assert memcache.get_memcache_values([]) == {}
        assert memcache.set_memcache_values({}) is True
    client.assert_not_called()


def test_incr_gives_up_after_lost_races():
    """If creation keeps losing the race, incr gives up with None."""
    memcache._state["down_until"] = 0.0
    client = mock.Mock()
    client.incr.return_value = None
    client.add.return_value = False
    with mock.patch.object(memcache, "get_memcache_client", lambda: client):
        assert memcache.incr_memcache_value("a") is None
    assert client.incr.call_count == 3
    assert client.add.call_count == 3


@requires_memcache
def test_roundtrip_types(key):
    """Test values of each supported type survive the server."""
    for val in [b"bytes", "text", {"a": [1, 2]}]:
        assert memcache.set_memcache_value(key, val, expire=10)
        assert memcache.get_memcache_value(key) == val
    assert memcache.get_memcache_value(key + "missing", "dflt") == "dflt"


@requires_memcache
def test_add_delete_touch(key):
    """Test add, touch, and delete semantics."""
    assert memcache.add_memcache_value(key, "1", expire=10)
    assert not memcache.add_memcache_value(key, "2", expire=10)
    assert memcache.get_memcache_value(key) == "1"
    assert memcache.touch_memcache_value(key, expire=10)
    assert memcache.delete_memcache_value(key)
    assert not memcache.delete_memcache_value(key)
    assert not memcache.touch_memcache_value(key, expire=10)


@requires_memcache
def test_many(key):
    """Test bulk operations."""
    vals = {f"{key}:{i}": i for i in range(3)}
    assert memcache.set_memcache_values(vals, expire=10)
    assert memcache.get_memcache_values(list(vals)) == vals


@requires_memcache
def test_counters(key):
    """Test incr creation, incr, and decr clamping."""
    assert memcache.incr_memcache_value(key, expire=10, initial=10) == 11
    assert memcache.incr_memcache_value(key) == 12
    assert memcache.decr_memcache_value(key, 20) == 0
    assert memcache.decr_memcache_value(key + "missing") is None


@requires_memcache
def test_memcached_decorator(key):
    """Test the cache-aside decorator only calls the function once."""
    calls = []

    @memcache.memcached(expire=10, prefix=key)
    def func(x):
        calls.append(x)
        return {"x": x}

    assert func(1) == {"x": 1}
    assert func(1) == {"x": 1}
    assert len(calls) == 1
