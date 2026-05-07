import streamlit as st
from job_tracker.config import settings
from streamlit.logger import get_logger

from job_tracker.email_extractor import (
    extract_application_from_email,
    build_application_from_extraction,
)
from job_tracker.gmail_parser import GmailParser
from job_tracker import db
from job_tracker.models import JobApplication
from job_tracker.presentation.application_form import application_form


logger = get_logger(__name__)

GOOGLE_CREDENTIALS_FILE = settings.credentials_file


def fetch_and_extract_emails(max_results: int = 25) -> list[JobApplication]:
    """Fetch recent job-related emails and extract application data.

    Args:
        max_results (int, optional): Maximum number of emails to process. Defaults to 25.

    Returns:
        list[JobApplication]: List of extracted job applications.
    """
    parser = GmailParser()
    emails = parser.fetch_recent_job_emails(max_results)
    candidates = []

    for email in emails:
        extracted = extract_application_from_email(email)
        if extracted:
            app = build_application_from_extraction(extracted, email["id"])
            candidates.append(app)

    return candidates


def validate_credentials_file() -> None:
    """Validate that the Google OAuth credentials file exists."""
    if not GOOGLE_CREDENTIALS_FILE.exists():
        st.error(
            f"Google OAuth credentials not found at `{GOOGLE_CREDENTIALS_FILE}`.\n\n"
            "**Setup:**...\n..."
        )
        raise FileNotFoundError(f"No such file: {GOOGLE_CREDENTIALS_FILE}")


def render_import_candidates(candidates: list[JobApplication]) -> None:
    """Render the confirmation UI for imported job applications."""
    if not candidates:
        st.warning(
            "No new job-related emails found. "
            "Either all are already imported, or none matched."
        )
        return

    st.success(
        f"Found **{len(candidates)}** candidate application(s). Review and confirm below."
    )
    saved_ids = set()

    for i, app in enumerate(candidates):
        if app.id in saved_ids:
            continue

        with st.expander(f"**{app.company}** — {app.role}", expanded=True):
            result = application_form(f"import_{i}", defaults=app)
            discard = st.button("✗ Discard", key=f"discard_{i}")

            if result:
                result.source_email_id = app.source_email_id
                db.add(result)
                saved_ids.add(app.id)
                st.success(f"Saved **{result.company} — {result.role}**")

            if discard:
                saved_ids.add(app.id)
                st.info("Discarded.")

    if st.button("Clear Import Queue"):
        st.rerun()


def render() -> None:
    """Render the 'Import from Gmail' page."""
    st.title("Import from Gmail")
    st.set_page_config(page_title="Import from Gmail", layout="wide")

    st.info(
        "This will fetch recent job-related emails from Gmail, "
        "extract application data using Claude, and let you "
        "confirm before saving anything.",
        icon="ℹ",
    )

    max_emails = st.slider("Max emails to scan", 1, 200, 25)

    if st.button("📬 Fetch & Extract", use_container_width=True):
        validate_credentials_file()

        try:
            with st.spinner("Connecting to Gmail and running extraction..."):
                candidates = fetch_and_extract_emails(max_emails)
        except OSError as e:
            logger.error(f"Error importing from Gmail: {e}")
            st.error("Error occurred, please try again later.")
            return

        render_import_candidates(candidates)
