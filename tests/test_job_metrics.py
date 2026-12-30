from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.models import Job


def add_job(session_factory, status):
    with session_factory() as db:
        db.add(
            Job(
                job_id=uuid4(),
                job_type="csv_clean",
                status=status,
                input_file_key="instance/uploads/input.csv",
                arguments={},
                attempt_count=0,
            )
        )
        db.commit()


def test_metrics_summary_counts_jobs_by_status(test_session_factory):
    add_job(test_session_factory, "PENDING")
    add_job(test_session_factory, "PENDING")
    add_job(test_session_factory, "PROCESSING")
    add_job(test_session_factory, "RETRY_WAIT")
    add_job(test_session_factory, "COMPLETED")
    add_job(test_session_factory, "FAILED")

    response = TestClient(app).get("/metrics/jobs/summary")

    assert response.status_code == 200
    assert response.json() == {
        "total_jobs": 6,
        "pending_jobs": 2,
        "processing_jobs": 1,
        "retry_wait_jobs": 1,
        "completed_jobs": 1,
        "failed_jobs": 1,
    }


def test_metrics_summary_returns_zeros_when_there_are_no_jobs(
    test_session_factory,
):
    response = TestClient(app).get("/metrics/jobs/summary")

    assert response.status_code == 200
    assert response.json() == {
        "total_jobs": 0,
        "pending_jobs": 0,
        "processing_jobs": 0,
        "retry_wait_jobs": 0,
        "completed_jobs": 0,
        "failed_jobs": 0,
    }