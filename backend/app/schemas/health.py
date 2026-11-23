"""Response schema for the health-check endpoint."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app_name: str
    version: str
    environment: str
    database: Literal["connected", "disconnected"]
    timestamp: datetime
