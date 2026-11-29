"""Pilot Report Data Model."""

from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, Field


class Priority(str, Enum):
    """Types of reports."""

    def __str__(self):
        """When we want the str repr."""
        return str(self.value)

    UA = "UA"
    UUA = "UUA"


class PilotReport(BaseModel):
    """A Pilot Report."""

    base_loc: str | None = None
    flight_level: Annotated[
        int | None,
        Field(
            description="The flight level of the aircraft in feet.",
            gt=0,
            lt=100000,  # 100k feet, arb
        ),
    ] = None
    text: str | None = None
    priority: Priority | None = None
    latitude: float | None = None
    longitude: float | None = None
    valid: datetime | None = None
    cwsu: str | None = None
    aircraft_type: str | None = None
    is_duplicate: bool = False
