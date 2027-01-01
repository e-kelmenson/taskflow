import logging
import uuid
from uuid import UUID
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Job
from app.schemas import JobStatusResponse, JobSummaryResponse



router = APIRouter()

logger = logging.getLogger("taskflow.api.jobs")

JobType = Literal["csv_validate", "csv_clean", "csv_aggregate"]

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
CHUNK_SIZE = 1024 * 1024

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "instance" / "uploads"


def save_upload(file: UploadFile, destination: Path) -> None:
    total_bytes = 0

    try:
        with destination.open("xb") as output_file:
            while chunk := file.file.read(CHUNK_SIZE):
                total_bytes += len(chunk)

                if total_bytes > MAX_UPLOAD_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="CSV file exceeds the 10 MB upload limit",
                    )

                output_file.write(chunk)

        if total_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="CSV file is empty",
            )

    except HTTPException:
        destination.unlink(missing_ok=True)
        raise
    except OSError:
        destination.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not store uploaded file",
        )


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def submit_job(
    file: Annotated[UploadFile, File()],
    job_type: Annotated[JobType, Form()],
    db: Annotated[Session, Depends(get_db)],
    group_by: Annotated[str | None, Form()] = None,
):
    filename = file.filename or ""

    if Path(filename).suffix.lower() != ".csv":
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Upload a file with a .csv extension",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

    job_id = uuid.uuid4()
    relative_file_key = Path("instance") / "uploads" / f"{job_id}.csv"
    file_path = PROJECT_ROOT / relative_file_key

    save_upload(file, file_path)

    arguments: dict[str, str] = {}

    if job_type == "csv_aggregate":
        if not group_by or not group_by.strip():
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="group_by is required for CSV aggregation",
            )
        arguments["group_by"] = group_by.strip()

    job = Job(
        job_id=job_id,
        job_type=job_type,
        status="PENDING",
        input_file_key=relative_file_key.as_posix(),
        arguments=arguments,
    )

    try:
        db.add(job)
        db.commit()
    except SQLAlchemyError as exc:
        db.rollback()
        file_path.unlink(missing_ok=True)

        logger.error(
            "Could not save submitted job",
            extra={
                "event": "job_submission_failed",
                "job_id": str(job_id),
                "job_type": job_type,
                "error_type": type(exc).__name__,
            },
        )
        
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save job",
        )

    logger.info(
        "Job submitted",
        extra={
            "event": "job_submitted",
            "job_id": str(job_id),
            "job_type": job_type,
            "status": "PENDING",
        },
    )

    return {
        "job_id": str(job_id),
        "status": job.status,
    }


@router.get("/{job_id}", response_model=JobStatusResponse)
def get_job(
    job_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    return job


@router.get(
    "/{job_id}/result",
    response_class=FileResponse,
    responses={
        404: {"description": "Job or result file not found"},
        409: {"description": "Job has not completed successfully"},
    },
)
def download_job_result(
    job_id: UUID,
    db: Annotated[Session, Depends(get_db)],
):
    job = db.get(Job, job_id)

    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found",
        )

    if job.status != "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Job result is not ready; current status is {job.status}",
        )

    if job.output_file_key is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Completed job has no result file",
        )

    results_dir = (PROJECT_ROOT / "instance" / "results").resolve()
    result_path = (PROJECT_ROOT / job.output_file_key).resolve()

    if not result_path.is_relative_to(results_dir):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Result file not found",
        )

    if not result_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Result file not found",
        )

    return FileResponse(
        path=result_path,
        media_type="text/csv",
        filename=f"taskflow-{job_id}.csv",
    )


@router.get(
    "",
    response_model=list[JobSummaryResponse],
    summary="List jobs",
)
def list_jobs(
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    statement = (
        select(Job)
        .order_by(Job.created_at.desc(), Job.job_id.desc())
        .limit(limit)
        .offset(offset)
    )

    return db.scalars(statement).all()