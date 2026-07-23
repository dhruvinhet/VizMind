"""Health API data models."""

from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Health endpoint response payload."""

    status: Literal["healthy"]
    service: str
    version: str
