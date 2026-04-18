"""
Data models for job application tracking.
"""

import uuid
from dataclasses import dataclass, field
from datetime import date
from enum import StrEnum


class ApplicationStatus(StrEnum):
    BOOKMARKED = "Bookmarked"
    APPLIED = "Applied"
    PHONE_SCREEN = "Phone Screen"
    INTERVIEW = "Interview"
    OFFER = "Offer"
    REJECTED = "Rejected"
    WITHDRAWN = "Withdrawn"
    GHOSTED = "Ghosted"


@dataclass
class JobApplication:
    company: str
    role: str
    status: ApplicationStatus = ApplicationStatus.APPLIED

    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    date_applied: str = field(default_factory=lambda: date.today().isoformat())
    url: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    notes: str | None = None
    source_email_id: str | None = None  # Gmail message ID for dedup
    last_updated: str = field(default_factory=lambda: date.today().isoformat())

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "company": self.company,
            "role": self.role,
            "status": self.status.value,
            "date_applied": self.date_applied,
            "url": self.url,
            "salary_min": self.salary_min,
            "salary_max": self.salary_max,
            "notes": self.notes,
            "source_email_id": self.source_email_id,
            "last_updated": self.last_updated,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "JobApplication":
        return cls(
            id=d.get("id", str(uuid.uuid4())[:8]),
            company=d["company"],
            role=d["role"],
            status=ApplicationStatus(d.get("status", "Applied")),
            date_applied=d.get("date_applied", date.today().isoformat()),
            url=d.get("url"),
            salary_min=d.get("salary_min"),
            salary_max=d.get("salary_max"),
            notes=d.get("notes"),
            source_email_id=d.get("source_email_id"),
            last_updated=d.get("last_updated", date.today().isoformat()),
        )

    @property
    def salary_display(self) -> str:
        if self.salary_min and self.salary_max:
            return f"${self.salary_min:,} – ${self.salary_max:,}"
        if self.salary_min:
            return f"${self.salary_min:,}+"
        if self.salary_max:
            return f"Up to ${self.salary_max:,}"
        return "—"
