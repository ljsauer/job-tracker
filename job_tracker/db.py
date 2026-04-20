"""
JSON-backed persistence layer.

Intentionally simple: one file, one list, load/save on every operation.
If the dataset grows large enough to feel slow, the interface is narrow
enough to swap in SQLite without touching anything else.
"""

import json
from datetime import date
from typing import Optional

from job_tracker.config import settings
from job_tracker.models import ApplicationStatus, JobApplication


def _load_raw() -> list[dict]:
    if not settings.data_file.exists():
        return []
    with settings.data_file.open() as f:
        return json.load(f)


def _save_raw(records: list[dict]) -> None:
    with settings.data_file.open("w") as f:
        json.dump(records, f, indent=2, default=str)


# --- Public API ---


def load_all() -> list[JobApplication]:
    return [JobApplication.from_dict(r) for r in _load_raw()]


def save_all(apps: list[JobApplication]) -> None:
    _save_raw([a.to_dict() for a in apps])


def add(app: JobApplication) -> None:
    records = _load_raw()
    records.append(app.to_dict())
    _save_raw(records)


def update(app: JobApplication) -> None:
    """Replace the record matching app.id in place."""
    app.last_updated = date.today().isoformat()
    records = _load_raw()
    for i, r in enumerate(records):
        if r["id"] == app.id:
            records[i] = app.to_dict()
            _save_raw(records)
            return
    raise KeyError(f"No application with id={app.id}")


def delete(app_id: str) -> None:
    records = [r for r in _load_raw() if r["id"] != app_id]
    _save_raw(records)


def get_by_id(app_id: str) -> Optional[JobApplication]:
    for r in _load_raw():
        if r["id"] == app_id:
            return JobApplication.from_dict(r)
    return None


def email_id_exists(email_id: str) -> bool:
    """Prevent duplicate imports from the same Gmail message."""
    return any(r.get("source_email_id") == email_id for r in _load_raw())


def status_counts() -> dict[str, int]:
    counts: dict[str, int] = {s.value: 0 for s in ApplicationStatus}
    for r in _load_raw():
        s = r.get("status", "Applied")
        counts[s] = counts.get(s, 0) + 1
    return counts
