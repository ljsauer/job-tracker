from job_tracker.email_extractor import (
    extract_application_from_email,
    build_application_from_extraction,
)

from job_tracker.gmail_parser import GmailParser
from streamlit.logger import get_logger

from job_tracker import db
import streamlit as st

from job_tracker.models import JobApplication
from job_tracker.config import settings
from job_tracker.presentation.application_form import application_form

logger = get_logger(__name__)


def render():
    st.title("Import from Gmail")
    st.set_page_config(page_title="Import from Gmail", layout="wide")

    st.info(
        "This will fetch recent job-related emails from Gmail, "
        "extract application data using Claude, and let you "
        "confirm before saving anything.",
        icon="ℹ️",
    )

    # Check credentials file exists
    if not settings.credentials_file.exists():
        st.error(
            f"Google OAuth credentials not found at `{settings.credentials_file}`.\n\n"
            "**Setup:**\n"
            "1. Go to [Google Cloud Console](https://console.cloud.google.com)\n"
            "2. Create a project → Enable Gmail API\n"
            "3. Create OAuth2 credentials (Desktop app)\n"
            "4. Download JSON → save as `credentials/google_credentials.json`\n"
            "5. Add your Gmail address as a test user under OAuth consent screen"
        )
        st.stop()

    max_emails = st.slider("Max emails to scan", 1, 200, 25)

    if st.button("📬 Fetch & Extract", use_container_width=True):
        with st.spinner("Connecting to Gmail and running extraction…"):
            try:
                candidates = fetch_and_extract_emails(max_emails)
            except FileNotFoundError as e:
                logger.info(f"Could not find email to import: {e}")
                st.stop()
            except OSError as e:
                logger.error(f"Error importing from Gmail: {e}")
                st.error("Error occurred, please try again later.")
                st.stop()

        if not candidates:
            st.warning(
                "No new job-related emails found. "
                "Either all are already imported, or none matched."
            )
            st.stop()

        st.success(
            f"Found **{len(candidates)}** candidate application(s). "
            f"Review and confirm below."
        )
        st.session_state["import_candidates"] = candidates

    # Confirmation UI
    if "import_candidates" in st.session_state:
        candidates: list[JobApplication] = st.session_state["import_candidates"]
        saved_ids = set()

        for i, app in enumerate(candidates):
            if app.id in saved_ids:
                continue

            with st.expander(f"**{app.company}** — {app.role}", expanded=True):
                # Editable confirmation form per candidate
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
            del st.session_state["import_candidates"]
            st.rerun()


def fetch_and_extract_emails(max_results: int = 25):
    parser = GmailParser()
    emails = parser.fetch_recent_job_emails(max_results)
    candidates = []
    for email in emails:
        extracted = extract_application_from_email(email)
        if extracted:
            app = build_application_from_extraction(extracted, email["id"])
            candidates.append(app)
    return candidates
