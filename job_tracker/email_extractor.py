import json

import ollama
from streamlit.logger import get_logger

from job_tracker.config import settings
from job_tracker.models import JobApplication, ApplicationStatus

logger = get_logger(__name__)

_EXTRACTION_SYSTEM = """\
You are a parser that extracts job application data from email text.
Respond ONLY with a valid JSON object — no markdown, no commentary.

Fields to extract (use null for anything not found):
{
  "company":    string | null,
  "role":       string | null,
  "url":        string | null,
  "salary_min": integer | null, // annual USD, numbers only
  "salary_max": integer | null,
  "status":     one of ["Applied", "Phone Screen", "Interview", "Offer", "Rejected", "Withdrawn"] | null,
  "notes":      string | null,  // one-two sentences that are of significant value to note, otherwise null
  "is_job_related": boolean,    // false if this email is clearly not job-related
}
"""


def extract_application_from_email(email: dict) -> dict | None:
    """
    Send email content to LLM and return a parsed dict, or None if
    LLM determines the email isn't job-related.
    """
    client = ollama.Client()

    prompt = f"Subject: {email['subject']}\nFrom: {email['sender']}\n\n{email['body']}"

    response = client.chat(
        model=settings.ollama_model,
        messages=[
            {"role": "system", "content": _EXTRACTION_SYSTEM},
            {"role": "user", "content": prompt},
        ],
    )

    raw = response.message.content
    logger.info(f"RAW RESPONSE: \n {raw}")

    if raw.startswith("```"):
        raw = raw.split("\n", 1)[-1]  # drop opening fence line
    if raw.endswith("```"):
        raw = raw.rsplit("```", 1)[0]  # drop closing fence
    raw = raw.strip()

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        logger.error(f"Invalid JSON: {raw}")
        return None

    if not data.get("is_job_related", True):
        logger.debug(f"Not job-related: {raw}")
        return None

    # company and role are required minimums
    if not data.get("company") or not data.get("role"):
        logger.debug(f"Could not extract company/role: {raw}")
        return None

    return data


def build_application_from_extraction(
    extracted: dict,
    email_id: str,
) -> JobApplication:
    """Map Claude's extracted dict to a JobApplication dataclass."""
    status_raw = extracted.get("status") or "Applied"
    try:
        status = ApplicationStatus(status_raw)
    except ValueError:
        status = ApplicationStatus.APPLIED

    return JobApplication(
        company=extracted["company"],
        role=extracted["role"],
        status=status,
        url=extracted.get("url"),
        salary_min=extracted.get("salary_min"),
        salary_max=extracted.get("salary_max"),
        notes=extracted.get("notes"),
        source_email_id=email_id,
    )
