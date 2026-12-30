from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict



class JobStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: UUID
    job_type: str
    status: str
    attempt_count: int
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_message: str | None


class JobSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: UUID
    job_type: str
    status: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None


class JobMetricsSummary(BaseModel):
    total_jobs: int
    pending_jobs: int
    processing_jobs: int
    retry_wait_jobs: int
    completed_jobs: int
    failed_jobs: int

    