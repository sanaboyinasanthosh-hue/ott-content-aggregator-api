from datetime import datetime
from typing import Literal

from pydantic import BaseModel

SyncStatus = Literal["queued", "running", "completed", "failed"]


class SyncJobResponse(BaseModel):
    job_id: str
    status: SyncStatus
    message: str


class SyncJobStatusResponse(BaseModel):
    job_id: str
    status: SyncStatus
    started_at: datetime | None = None
    completed_at: datetime | None = None
    synced_titles: int = 0
    created_titles: int = 0
    updated_titles: int = 0
    error: str | None = None
