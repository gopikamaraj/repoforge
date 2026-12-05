"""Runtime configuration: data directory and logging."""

from __future__ import annotations

import json
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

DATA_DIR_ENV = "REPOFORGE_DATA_DIR"
DEFAULT_DATA_DIR_NAME = "repoforge-data"
SNAPSHOT_SCHEMA_VERSION = "repoforge.snapshot/1"


def resolve_data_dir(explicit: Path | None = None) -> Path:
    """Data directory precedence: explicit argument > $REPOFORGE_DATA_DIR > ./repoforge-data."""
    if explicit is not None:
        return explicit.expanduser().resolve()
    env = os.environ.get(DATA_DIR_ENV)
    if env:
        return Path(env).expanduser().resolve()
    return (Path.cwd() / DEFAULT_DATA_DIR_NAME).resolve()


class JsonLogFormatter(logging.Formatter):
    """One JSON object per line on stderr; extra fields passed via ``extra={"fields": {...}}``."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "WARNING") -> None:
    root = logging.getLogger("repoforge")
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonLogFormatter())
    root.addHandler(handler)
    root.setLevel(level.upper())
    root.propagate = False
