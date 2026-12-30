from datetime import datetime
from uuid import uuid4

import pytest

from app.models import Job
from app import worker



def create_pending_job(session_factory):
    job_id = uuid4()

    with session_factory() as db:
        db.add(
            Job(
                job_id=job_id,
                job_type="csv_clean",
                status="PENDING",
                input_file_key="instance/uploads/test.csv",
                arguments={},
            )
        )
        db.commit()

    return job_id


def test_claim_next_job_marks_job_processing(test_session_factory):
    job_id = create_pending_job(test_session_factory)

    claimed = worker.claim_next_job()

    assert claimed is not None
    assert claimed.job_id == job_id
    assert claimed.attempt_count == 1

    with test_session_factory() as db:
        job = db.get(Job, job_id)

        assert job.status == "PROCESSING"
        assert job.attempt_count == 1
        assert job.started_at is not None


def test_claim_next_job_does_not_claim_processing_job_again(
    test_session_factory,
):
    create_pending_job(test_session_factory)

    first_claim = worker.claim_next_job()
    second_claim = worker.claim_next_job()

    assert first_claim is not None
    assert second_claim is None


def test_mark_completed_saves_output_and_finish_time(test_session_factory):
    job_id = create_pending_job(test_session_factory)
    worker.claim_next_job()

    worker.mark_completed(
        job_id,
        "instance/results/result.csv",
    )

    with test_session_factory() as db:
        job = db.get(Job, job_id)

        assert job.status == "COMPLETED"
        assert job.output_file_key == "instance/results/result.csv"
        assert job.finished_at is not None
        assert job.next_attempt_at is None


def test_retryable_failure_waits_until_scheduled_time(test_session_factory):
    job_id = create_pending_job(test_session_factory)
    first_claim = worker.claim_next_job()

    worker.mark_failed_or_retry(
        job_id,
        "Temporary file processing error",
        retryable=True,
    )

    with test_session_factory() as db:
        job = db.get(Job, job_id)

        assert job.status == "RETRY_WAIT"
        assert job.attempt_count == 1
        assert job.next_attempt_at is not None
        assert job.finished_at is None

        # Make the retry due without sleeping in the test.
        job.next_attempt_at = datetime(2000, 1, 1)
        db.commit()

    second_claim = worker.claim_next_job()

    assert first_claim is not None
    assert second_claim is not None
    assert second_claim.job_id == job_id
    assert second_claim.attempt_count == 2


def test_permanent_failure_becomes_failed(test_session_factory):
    job_id = create_pending_job(test_session_factory)
    worker.claim_next_job()

    worker.mark_failed_or_retry(
        job_id,
        "CSV row has the wrong number of fields",
        retryable=False,
    )

    with test_session_factory() as db:
        job = db.get(Job, job_id)

        assert job.status == "FAILED"
        assert job.error_message == "CSV row has the wrong number of fields"
        assert job.finished_at is not None
        assert job.next_attempt_at is None


def test_retryable_failure_after_attempt_limit_becomes_failed(
    test_session_factory,
):
    job_id = uuid4()

    with test_session_factory() as db:
        db.add(
            Job(
                job_id=job_id,
                job_type="csv_clean",
                status="PROCESSING",
                input_file_key="instance/uploads/test.csv",
                arguments={},
                attempt_count=worker.MAX_ATTEMPTS,
            )
        )
        db.commit()

    worker.mark_failed_or_retry(
        job_id,
        "Temporary file processing error",
        retryable=True,
    )

    with test_session_factory() as db:
        job = db.get(Job, job_id)

        assert job.status == "FAILED"
        assert job.finished_at is not None
        assert job.next_attempt_at is None