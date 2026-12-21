"""Test GHCNh parsing, joy."""

from pyiem.ncei.ghcnh import process_file
from pyiem.util import get_test_filepath


def test_kdca_updated_schema():
    """Test the 21 Dec 2026 GHCHh updated reality."""
    fn = get_test_filepath("GHCNh/GHCNh_USW00013743_por.psv")
    res = list(process_file(fn))
    assert len(res) == 4
