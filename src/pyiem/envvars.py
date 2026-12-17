"""A reference for environment variables used by the IEM."""

from enum import StrEnum


class EnvVars(StrEnum):
    """Environment variables used by pyIEM."""

    PYIEM_MEMCACHED_SERVER = "PYIEM_MEMCACHED_SERVER"
    """``host:port`` of the memcached server, default ``iem-memcached:11211``.
    """

    CARTOPY_OFFLINE_SHARED = "CARTOPY_OFFLINE_SHARED"
    """Directory with Cartopy data files, takes precedence over
    ``CARTOPY_DATA_DIR`` when drawing natural earth features.
    """

    CARTOPY_DATA_DIR = "CARTOPY_DATA_DIR"
    """Fallback directory with Cartopy data files."""

    TEST_DATA_DIR = "TEST_DATA_DIR"
    """Data directory consulted by pooch, defaulted to ``/tmp`` by
    ``pyiem.plot.use_agg`` when unset.
    """
