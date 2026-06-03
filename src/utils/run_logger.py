from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class RunLogger:
    def __init__(self, log_dir: Path, filename: str = "scrape-events.jsonl") -> None:
        log_dir.mkdir(parents=True, exist_ok=True)
        self._path = log_dir / filename

    @property
    def path(self) -> Path:
        return self._path

    def info(self, event: str, **fields: Any) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": "info",
            "event": event,
            **fields,
        }
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, sort_keys=True) + "\n")

    def warning(self, event: str, **fields: Any) -> None:
        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": "warning",
            "event": event,
            **fields,
        }
        with self._path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, sort_keys=True) + "\n")
