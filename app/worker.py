import csv
import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from app.models import Job
from app.processing.csv_aggregation import aggregate_csv
from app.processing.csv_cleaning import clean_csv
from app.processing.csv_validation import validate_csv


logger = logging.getLogger("taskflow.worker")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = PROJECT_ROOT / "instance" / "results"

POLL_INTERVAL_SECONDS = 2
MAX_ATTEMPTS = 3
RETRY_BASE_SECONDS = 5
RETRY_MAX_SECONDS = 60


@dataclass(frozen=True)
class ClaimedJob:
    job_id: UUID
    job_type: str
    input_file_key: str
    arguments: dict[str, Any]
    attempt_count: int


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def claim_next_job() -> ClaimedJob | None:
    now = utc_now()

    eligible_job = or_(
        Job.status == "PENDING",
        and_(
            Job.status == "RETRY_WAIT",
            Job.next_attempt_at <= now,
        ),
    )

    with SessionLocal() as db:
        statement = (
            select(Job)
            .where(eligible_job)
            .order_by(Job.created_at)
            .with_for_update(skip_locked=True)
            .limit(1)
        )

        job = db.scalar(statement)

        if job is None:
            return None

        job.status = "PROCESSING"
        job.attempt_count += 1

        if job.started_at is None:
            job.started_at = now

        job.next_attempt_at = None
        job.error_message = None

        claimed = ClaimedJob(
            job_id=job.job_id,
            job_type=job.job_type,
            input_file_key=job.input_file_key,
            arguments=dict(job.arguments or {}),
            attempt_count=job.attempt_count,
        )

        db.commit()
        return claimed


def local_file_path(file_key: str) -> Path:
    relative_path = Path(file_key)

    if relative_path.is_absolute() or ".." in relative_path.parts:
        raise ValueError("Job contains an invalid file reference")

    resolved_path = (PROJECT_ROOT / relative_path).resolve()

    if not resolved_path.is_relative_to(PROJECT_ROOT):
        raise ValueError("Job contains an invalid file reference")

    return resolved_path


def write_validation_report(result: Any, output_path: Path) -> None:
    with output_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.writer(output_file)
        writer.writerow(["metric", "value"])
        writer.writerow(["is_valid", result.is_valid])
        writer.writerow(["data_rows_checked", result.data_rows_checked])
        writer.writerow([
            "missing_required_columns",
            ", ".join(result.missing_required_columns),
        ])
        writer.writerow(["malformed_row_count", result.malformed_row_count])
        writer.writerow([
            "malformed_row_numbers",
            ", ".join(map(str, result.malformed_row_numbers)),
        ])


def process_job(job: ClaimedJob) -> str:
    input_path = local_file_path(job.input_file_key)

    output_relative_path = (
        Path("instance") / "results" / f"{job.job_id}.csv"
    )
    output_path = PROJECT_ROOT / output_relative_path
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if job.job_type == "csv_clean":
        clean_csv(input_path, output_path)

    elif job.job_type == "csv_validate":
        required_columns = job.arguments.get("required_columns", ())
        result = validate_csv(input_path, required_columns)
        write_validation_report(result, output_path)

    elif job.job_type == "csv_aggregate":
        group_by = job.arguments.get("group_by")
        if not isinstance(group_by, str) or not group_by.strip():
            raise ValueError("Aggregation job is missing its group_by column")
        aggregate_csv(input_path, output_path, group_by)

    else:
        raise ValueError(f"Unsupported job type: {job.job_type}")

    return output_relative_path.as_posix()


def mark_completed(job_id: UUID, output_file_key: str) -> None:
    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if job is None:
            return

        job.status = "COMPLETED"
        job.output_file_key = output_file_key
        job.finished_at = utc_now()
        job.next_attempt_at = None
        job.error_message = None
        db.commit()


def mark_failed_or_retry(job_id: UUID, message: str, retryable: bool) -> None:
    now = utc_now()

    with SessionLocal() as db:
        job = db.get(Job, job_id)
        if job is None:
            return

        job.error_message = message

        if retryable and job.attempt_count < MAX_ATTEMPTS:
            delay_seconds = min(
                RETRY_BASE_SECONDS * (2 ** (job.attempt_count - 1)),
                RETRY_MAX_SECONDS,
            )
            job.status = "RETRY_WAIT"
            job.next_attempt_at = now + timedelta(seconds=delay_seconds)
        else:
            job.status = "FAILED"
            job.finished_at = now
            job.next_attempt_at = None

        db.commit()


def run_once() -> bool:
    job = claim_next_job()

    if job is None:
        return False

    try:
        output_file_key = process_job(job)
    except (ValueError, csv.Error) as exc:
        # Bad input and unsupported operations won't improve with a retry.
        logger.info("Job %s failed validation", job.job_id)
        mark_failed_or_retry(job.job_id, str(exc), retryable=False)
    except FileNotFoundError:
        logger.info("Job %s input file was not found", job.job_id)
        mark_failed_or_retry(
            job.job_id,
            "Input file was not found",
            retryable=False,
        )
    except OSError:
        # A temporary file-system problem may succeed on a later attempt.
        logger.exception("I/O failure processing job %s", job.job_id)
        mark_failed_or_retry(
            job.job_id,
            "Temporary file processing error",
            retryable=True,
        )
    except Exception:
        # Unexpected bugs should be visible in logs and shouldn't loop forever.
        logger.exception("Unexpected error processing job %s", job.job_id)
        mark_failed_or_retry(
            job.job_id,
            "Unexpected processing error",
            retryable=False,
        )
    else:
        mark_completed(job.job_id, output_file_key)

    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    logger.info("TaskFlow local worker started")

    while True:
        try:
            found_job = run_once()
        except SQLAlchemyError:
            logger.exception("Database error in worker")
            found_job = False

        if not found_job:
            time.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    main()