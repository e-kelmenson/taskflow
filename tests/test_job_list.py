from datetime import datetime, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.models import Job


def add_job(session_factory, created_at):
    job_id = uuid4()

    with session_factory() as db:
        db.add(
            Job(
                job_id=job_id,
                job_type="csv_clean",
                status="COMPLETED",
                input_file_key="instance/uploads/input.csv",
                output_file_key="instance/results/output.csv",
                arguments={},
                attempt_count=1,
                created_at=created_at,
                started_at=created_at,
                finished_at=created_at,
            )
        )
        db.commit()

    return job_id


def test_list_jobs_returns_newest_first_without_file_paths(test_session_factory):
    older_id = add_job(
        test_session_factory,
        datetime(2025, 1, 1, tzinfo=timezone.utc),
    )
    newer_id = add_job(
        test_session_factory,
        datetime(2025, 1, 2, tzinfo=timezone.utc),
    )

    response = TestClient(app).get("/jobs")

    assert response.status_code == 200
    assert [item["job_id"] for item in response.json()] == [
        str(newer_id),
        str(older_id),
    ]
    assert "input_file_key" not in response.json()[0]
    assert "output_file_key" not in response.json()[0]


def test_list_jobs_applies_limit_and_offset(test_session_factory):
    add_job(test_session_factory, datetime(2025, 1, 1, tzinfo=timezone.utc))
    middle_id = add_job(
        test_session_factory,
        datetime(2025, 1, 2, tzinfo=timezone.utc),
    )
    add_job(test_session_factory, datetime(2025, 1, 3, tzinfo=timezone.utc))

    response = TestClient(app).get("/jobs?limit=1&offset=1")

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["job_id"] == str(middle_id)


def test_list_jobs_returns_empty_list_when_no_jobs_exist(test_session_factory):
    response = TestClient(app).get("/jobs")

    assert response.status_code == 200
    assert response.json() == []


def test_list_jobs_rejects_invalid_pagination(test_session_factory):
    zero_limit = TestClient(app).get("/jobs?limit=0")
    too_large_limit = TestClient(app).get("/jobs?limit=101")
    negative_offset = TestClient(app).get("/jobs?offset=-1")

    assert zero_limit.status_code == 422
    assert too_large_limit.status_code == 422
    assert negative_offset.status_code == 422