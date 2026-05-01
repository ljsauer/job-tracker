"""
Gmail integration: OAuth2 authentication, email fetching, and
Claude-powered structured extraction.

Authentication flow:
  1. First run: opens a browser window for Google OAuth consent.
  2. Token saved to credentials/token.json — never committed to git.
  3. Subsequent runs refresh silently.

Extraction:
  - Emails are pre-filtered by GMAIL_SEARCH_QUERY to reduce noise.
  - Each email body is sent to Claude (Haiku) with a strict JSON prompt.
  - Results are validated before surfacing to the UI.
"""

import base64
import json
from streamlit.logger import get_logger
import os
import socket
import wsgiref.simple_server
import wsgiref.util
from typing import Optional

import anthropic
from job_tracker import db
from job_tracker.config import settings
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
import webbrowser
from google_auth_oauthlib.flow import _RedirectWSGIApp, _WSGIRequestHandler
from job_tracker.models import ApplicationStatus, JobApplication


logger = get_logger(__name__)

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------


def get_gmail_service():
    creds: Optional[Credentials] = None

    if settings.token_file.exists():
        try:
            creds = Credentials.from_authorized_user_file(
                str(settings.token_file), settings.gmail_scopes
            )
        except Exception as e:
            logger.warning(f"Malformed token file, wiping. Cause: {e}")
            settings.token_file.unlink()
            creds = None

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            logger.info(f"Auth token refreshed. Scopes: {creds.scopes}")
        except Exception as e:
            logger.error(f"Token refresh failed, forcing re-auth: {e}")
            settings.token_file.unlink()
            creds = None

    if not creds or not creds.valid:
        if not settings.credentials_file.exists():
            raise FileNotFoundError(
                f"Google credentials not found at {settings.credentials_file}."
            )
        os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"
        flow = InstalledAppFlow.from_client_secrets_file(
            str(settings.credentials_file), settings.gmail_scopes
        )
        creds = _run_local_server_force_port(flow, port=8080)

    if not creds or not creds.valid:
        raise RuntimeError("Failed to obtain valid credentials.")

    with settings.token_file.open("w") as f:
        f.write(creds.to_json())

    logger.info(f"Building Gmail service. Valid: {creds.valid}, Scopes: {creds.scopes}")
    return build("gmail", "v1", credentials=creds)


def _run_local_server_force_port(flow, port: int) -> Credentials:
    """
    Wrapper around run_local_server that guarantees the port is released
    by setting SO_REUSEADDR before binding.
    """

    wsgi_app = _RedirectWSGIApp("Authorization complete. You may close this window.")
    server = wsgiref.simple_server.make_server(
        "localhost",
        port,
        wsgi_app,
        handler_class=_WSGIRequestHandler,
    )
    server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    redirect_uri = f"http://localhost:{port}/"
    flow.redirect_uri = redirect_uri

    auth_url, _ = flow.authorization_url()
    webbrowser.open(auth_url)

    server.handle_request()  # Blocks until callback received
    server.server_close()  # Explicitly release the port

    auth_response = wsgi_app.last_request_uri
    flow.fetch_token(authorization_response=auth_response)
    return flow.credentials


# ---------------------------------------------------------------------------
# Email fetching
# ---------------------------------------------------------------------------


def _decode_body(payload: dict) -> str:
    """Recursively extract plain-text body from a Gmail message payload."""
    mime = payload.get("mimeType", "")

    if mime == "text/plain":
        data = payload.get("body", {}).get("data", "")
        return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="replace")

    if mime.startswith("multipart/"):
        parts = payload.get("parts", [])
        # Prefer plain text; fall back to html
        for part in parts:
            if part.get("mimeType") == "text/plain":
                return _decode_body(part)
        for part in parts:
            text = _decode_body(part)
            if text:
                return text

    return ""


def fetch_recent_job_emails(max_results: int = 25) -> list[dict]:
    """
    Return a list of dicts with keys: id, subject, sender, body.
    Only fetches emails not already imported (checked against source_email_id).
    """
    service = get_gmail_service()

    result = (
        service.users()
        .messages()
        .list(
            userId="me",
            q=settings.gmail_search_query,
            maxResults=max_results,
        )
        .execute()
    )

    logger.debug(f"Got result from Gmail service: {result}")

    messages = result.get("messages", [])
    emails = []

    for msg_ref in messages:
        msg_id = msg_ref["id"]

        # Skip already-imported emails
        if db.email_id_exists(msg_id):
            logger.debug(f"Already imported email: {msg_ref}")
            continue

        msg = (
            service.users()
            .messages()
            .get(userId="me", id=msg_id, format="full")
            .execute()
        )

        headers = {h["name"]: h["value"] for h in msg["payload"].get("headers", [])}
        body = _decode_body(msg["payload"])

        emails.append(
            {
                "id": msg_id,
                "subject": headers.get("Subject", "(no subject)"),
                "sender": headers.get("From", ""),
                "body": body[:4000],  # Truncate — we don't need the full thread
            }
        )

    return emails


# ---------------------------------------------------------------------------
# Claude extraction
# ---------------------------------------------------------------------------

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
    Send email content to Claude and return a parsed dict, or None if
    Claude determines the email isn't job-related.
    """
    client = anthropic.Anthropic()

    prompt = f"Subject: {email['subject']}\nFrom: {email['sender']}\n\n{email['body']}"

    response = client.messages.create(
        model=settings.anthropic_model,
        max_tokens=1024,
        system=_EXTRACTION_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text.strip()

    if response.stop_reason != "end_turn":
        logger.error(
            f"Extraction truncated (stop_reason={response.stop_reason}): {raw}"
        )
        return None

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


# ---------------------------------------------------------------------------
# High-level pipeline (called from UI)
# ---------------------------------------------------------------------------


def import_from_gmail(max_results: int = 25) -> list[JobApplication]:
    """
    Full pipeline: fetch → extract → return list of candidate applications.
    Does NOT persist — the UI confirms before calling db.add().
    """
    logger.info(f"Attempting to fetch {max_results} emails from Gmail. . .")
    emails = fetch_recent_job_emails(max_results)
    logger.info(f"Fetched {len(emails)} emails from Gmail")

    candidates = []
    for email in emails:
        extracted = extract_application_from_email(email)
        if extracted:
            app = build_application_from_extraction(extracted, email["id"])
            candidates.append(app)

    return candidates
