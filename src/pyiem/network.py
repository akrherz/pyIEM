"""Network Table."""

from collections import OrderedDict
from datetime import date, datetime

import requests

from pyiem.util import LOG


class Table:
    """Our class"""

    def __init__(
        self,
        network: str | list[str] | None = None,
        cursor=None,
        only_online: bool = True,
        networkclass: str | None = None,
        timeout: int = 10,
        retries: int = 2,
    ):
        """A class representing a network(s) of IEM metadata

        Args:
          network (str | list[str]): A network identifier used by the IEM,
            this can be either a string or a list of strings.
          cursor: deprecated as data generated via web request
          only_online (bool,optional): Should the listing of stations include
            only those that are currently flagged as online.
          networkclass (str,optional): A network class identifier that is
            generally a wildcard match, ie ASOS, CLIMATE, COOP, DCP, etc...
          timeout (int,optional): The number of seconds to wait for a response
            from the IEM service before timing out. Defaults to 10 seconds.
          retries (int,optional): The number of times to retry the request in
            case of failure. Defaults to 2.
        """
        self.sts: dict[str, dict] = OrderedDict()
        if networkclass is not None:
            urlpart = f"networkclass={networkclass}"
        else:
            if network is None:
                return
            if isinstance(network, str):
                network = [network]
            if len(network) > 10:
                raise ValueError(
                    "Can not specify more than 10 networks at a time"
                )
            urlpart = f"network={','.join(network)}"

        # This is the IEM fronted by Cloud Flare
        service_url = (
            "https://iem.weather.im/json/network.py?"
            f"{urlpart}&only_online={'1' if only_online else '0'}"
        )
        for attempt in range(retries):
            try:
                resp = requests.get(service_url, timeout=timeout)
                resp.raise_for_status()
                jsondata = resp.json()
                break
            except requests.RequestException as exp:
                LOG.info(
                    "Attempt %s failed for URL %s: %s",
                    attempt + 1,
                    service_url,
                    exp,
                )
                if attempt == retries - 1:
                    raise RuntimeError(
                        f"Failed to fetch network data from {service_url} "
                        f"after {retries} attempts of {timeout} seconds per."
                    ) from exp

        for row in jsondata["stations"]:
            self.sts[row["id"]] = dict(row)
            for col in ["archive_begin", "archive_end", "modified"]:
                val = row.get(col)
                if val is None:
                    continue
                try:
                    self.sts[row["id"]][col] = datetime.strptime(
                        val, "%Y-%m-%dT%H:%M:%S%z"
                    )
                except ValueError as exp:
                    self.sts[row["id"]][col] = None
                    LOG.debug(
                        "Failed to parse datetime for column %s "
                        "with value %s: %s",
                        col,
                        val,
                        exp,
                    )
            for entry in row["threading"]:
                for col in ["begin_date", "end_date"]:
                    val = entry.get(col)
                    if val is None:
                        continue
                    try:
                        entry[col] = datetime.strptime(val, "%Y-%m-%d").date()
                    except ValueError as exp:
                        entry[col] = None
                        LOG.debug(
                            "Failed to parse threading date for column %s "
                            "with value %s: %s",
                            col,
                            val,
                            exp,
                        )

    def get_threading_id(self, sid, valid: date) -> str | None:
        """Return a station identifier (not iemid) based on threading.

        Lookup what the threaded station identifier is based on this given
        timestamp/date.

        Args:
          sid (str): station identifier to check threading for.
          valid (datetime.date): lookup for comparison.
        """
        entry = self.sts.get(sid)
        if entry is None or not entry["threading"]:
            return None
        for tinfo in entry["threading"]:
            if valid < tinfo["begin_date"] or valid >= tinfo["end_date"]:
                continue
            return self.get_id_by_key("iemid", tinfo["iemid"])
        return None

    def get_id_by_key(self, key, value) -> str | None:
        """Find a station id by a given attribute = value.

        Args:
          key (str): attribute to lookup.
          value (mixed): value to compare against

        Returns:
          station_id
        """
        for sid, info in self.sts.items():
            if info.get(key) == value:
                return sid
        return None
