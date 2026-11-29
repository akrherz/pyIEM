"""Data Model for CWA."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict
from shapely.geometry import Polygon


class CWAModel(BaseModel):
    """A Center Weather Advisory."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    center: str
    expire: datetime
    geom: Polygon
    issue: datetime
    is_corrected: bool
    narrative: str
    num: int
