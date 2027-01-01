import json
import logging

from app.logging_config import JsonLogFormatter



def test_json_formatter_includes_event_and_job_fields():
    record = logging.LogRecord(
        name="taskflow.worker",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Job claimed",
        args=(),
        exc_info=None,
    )
    record.event = "job_claimed"
    record.job_id = "123"
    record.status = "PROCESSING"
    record.attempt_count = 1

    formatted = JsonLogFormatter().format(record)
    payload = json.loads(formatted)

    assert payload["message"] == "Job claimed"
    assert payload["event"] == "job_claimed"
    assert payload["job_id"] == "123"
    assert payload["status"] == "PROCESSING"
    assert payload["attempt_count"] == 1
    assert payload["level"] == "INFO"