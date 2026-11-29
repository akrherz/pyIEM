"""Storage of MCD stuff."""

from typing import Annotated

from pydantic import BaseModel, Field


class MostProbableTags(BaseModel):
    hail: Annotated[str | None, Field(description="Hail")] = None
    tornado: Annotated[str | None, Field(description="Tornado")] = None
    gust: Annotated[str | None, Field(description="Wind Gust")] = None
