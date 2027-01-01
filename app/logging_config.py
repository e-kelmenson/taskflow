import json
import logging
from datetime import datetime, timezone

STRUCTURED_FIELDS = {
    "event",
    "job_id",
    "job_type",
    "status",
    "attempt_count",
    "duration_ms",
    "error_type",
    "retry_delay_seconds",
}


class JsonLogFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        for field in STRUCTURED_FIELDS:
            if hasattr(record, field):
                payload[field] = getattr(record, field)

        if record.exc_info:
            payload["exception_type"] = record.exc_info[0].__name__

        return json.dumps(payload)


def configure_logging() -> None:
    taskflow_logger = logging.getLogger("taskflow")
    taskflow_logger.setLevel(logging.INFO)
    taskflow_logger.propagate = False

    has_json_handler = any(
        isinstance(handler.formatter, JsonLogFormatter)
        for handler in taskflow_logger.handlers
    )

    if not has_json_handler:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        taskflow_logger.addHandler(handler)

        