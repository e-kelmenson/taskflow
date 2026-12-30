from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job
from app.schemas import JobMetricsSummary


router = APIRouter()

JOB_STATUSES = (
    "PENDING",
    "PROCESSING",
    "RETRY_WAIT",
    "COMPLETED",
    "FAILED",
)


@router.get(
    "/jobs/summary",
    response_model=JobMetricsSummary,
    summary="Summarize job statuses",
)
def get_job_metrics(
    db: Annotated[Session, Depends(get_db)],
):
    statement = (
        select(Job.status, func.count(Job.job_id))
        .group_by(Job.status)
    )

    status_counts = {status: 0 for status in JOB_STATUSES}

    for job_status, count in db.execute(statement):
        status_counts[job_status] = count

    return JobMetricsSummary(
        total_jobs=sum(status_counts.values()),
        pending_jobs=status_counts["PENDING"],
        processing_jobs=status_counts["PROCESSING"],
        retry_wait_jobs=status_counts["RETRY_WAIT"],
        completed_jobs=status_counts["COMPLETED"],
        failed_jobs=status_counts["FAILED"],
    )