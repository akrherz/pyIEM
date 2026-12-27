"""A reference for environment variables used by the IEM."""

import os
from enum import StrEnum


class EnvVars(StrEnum):
    """Environment variables used by pyIEM."""

    PYIEM_IEM_HOSTNAME = "PYIEM_IEM_HOSTNAME"
    """Hostname of the IEM server, defaulted to ``iem.weather.im``.
    """

    PYIEM_MEMCACHED_SERVER = "PYIEM_MEMCACHED_SERVER"
    """``host:port`` of the memcached server, default ``iem-memcached:11211``.
    """


DEFAULTS = {
    EnvVars.PYIEM_IEM_HOSTNAME: "iem.weather.im",
    EnvVars.PYIEM_MEMCACHED_SERVER: "iem-memcached:11211",
}


def _helper(key: EnvVars) -> str:
    """Fetch the value of an environment variable, falling back to the default
       if unset.

    Args:
        key (EnvVars): The environment variable key to fetch.

    Returns:
        str: The value of the environment variable, or the default if unset.
    """
    return os.getenv(key.value, DEFAULTS[key])


def get_iem_hostname() -> str:
    """Fetch the IEM hostname from the environment."""
    return _helper(EnvVars.PYIEM_IEM_HOSTNAME)


def get_memcached_server() -> str:
    """Fetch the memcached server from the environment."""
    return _helper(EnvVars.PYIEM_MEMCACHED_SERVER)
