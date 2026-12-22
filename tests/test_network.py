"""See if we can do stuff with the network"""

from datetime import date

import pytest
import responses

from pyiem.network import Table as NetworkTable


@responses.activate()
def test_bad_dates_in_json():
    """Test bad dates in json."""
    responses.add(
        responses.GET,
        "https://iem.weather.im/json/network.py?network=XXX&only_online=1",
        body=(
            '{"stations":[{"id":"XXX","threading":'
            '[{"begin_date":"bad","end_date":null,"iemid":"XXX"}]}]}'
        ),
        status=200,
    )
    nt = NetworkTable("XXX")
    assert nt.sts["XXX"]["threading"][0]["begin_date"] is None
    assert nt.sts["XXX"]["threading"][0]["end_date"] is None


@responses.activate()
def test_bad_json():
    """Test when things go bad."""
    responses.add(
        responses.GET,
        "https://iem.weather.im/json/network.py?network=IA_ASOS&only_online=1",
        body="not json",
        status=200,
    )
    with pytest.raises(RuntimeError):
        NetworkTable("IA_ASOS")


def test_climodat_network():
    """Test some things that happen with climodat network."""
    nt = NetworkTable("IACLIMATE")
    assert nt.get_threading_id("IATDSM", date(2024, 6, 1)) is not None
    assert nt.get_threading_id("IATDSM", date(1804, 6, 1)) is None
    assert nt.get_id_by_key("bogus", "XXX") is None
    assert nt.get_threading_id("BASD@---", date(2024, 6, 1)) is None


def test_no_network():
    """Test that we call properly."""
    with pytest.raises(ValueError):
        NetworkTable(["IA_ASOS"] * 11)


def test_basic():
    """basic test of constructor"""
    nt = NetworkTable("IA_ASOS")
    assert nt.sts is not None


def test_noop_none_network():
    """Test that passing None as the network."""
    nt = NetworkTable(None)
    assert nt.sts == {}


def test_passing_networkclass():
    """Test that passing a networkclass works correctly."""
    nt = NetworkTable(networkclass="ASOS")
    assert nt.sts is not None
