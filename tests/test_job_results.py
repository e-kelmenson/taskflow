from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app import routes
from app.main import app
from app.models import Job


def create_job(session_factory, status, output_file_key=None):
    job_id = uuid4()

    with session_factory() as db:
        db.add(
            Job(
                job_id=job_id,
                job_type="csv_clean",
                status=status,
                input_file_key="instance/uploads/input.csv",
                output_file_key=output_file_key,
                arguments={},
                attempt_count=1,
            )
        )
        db.commit()

    return job_id


def test_completed_job_returns_result_file(test_session_factory, tmp_path, monkeypatch):
    monkeypatch.setattr(routes.jobs, "PROJECT_ROOT", tmp_path)

    job_id = uuid4()
    output_key = f"instance/results/{job_id}.csv"
    result_path = tmp_path / output_key
    result_path.parent.mkdir(parents=True)
    result_path.write_text(
        "name,city\nAda,London\n",
        encoding="utf-8",
    )

    with test_session_factory() as db:
        db.add(
            Job(
                job_id=job_id,
                job_type="csv_clean",
                status="COMPLETED",
                input_file_key="instance/uploads/input.csv",
                output_file_key=output_key,
                arguments={},
                attempt_count=1,
            )
        )
        db.commit()

    response = TestClient(app).get(f"/jobs/{job_id}/result")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.content == b"name,city\nAda,London\n"


def test_pending_job_has_no_result_yet(test_session_factory):
    job_id = create_job(test_session_factory, status="PENDING")

    response = TestClient(app).get(f"/jobs/{job_id}/result")

    assert response.status_code == 409


def test_unknown_job_returns_404(test_session_factory):
    response = TestClient(app).get(f"/jobs/{uuid4()}/result")

    assert response.status_code == 404


def test_missing_result_file_returns_404(
    test_session_factory,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(routes.jobs, "PROJECT_ROOT", tmp_path)

    job_id = uuid4()
    output_key = f"instance/results/{job_id}.csv"

    with test_session_factory() as db:
        db.add(
            Job(
                job_id=job_id,
                job_type="csv_clean",
                status="COMPLETED",
                input_file_key="instance/uploads/input.csv",
                output_file_key=output_key,
                arguments={},
                attempt_count=1,
            )
        )
        db.commit()

    response = TestClient(app).get(f"/jobs/{job_id}/result")

    assert response.status_code == 404