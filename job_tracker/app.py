"""
Job Application Tracker — Streamlit UI

Run with:
    streamlit run app.py
"""

import logging
from datetime import date

import db
import gmail_parser
import pandas as pd
import streamlit as st

from models import ApplicationStatus, JobApplication
from config import CREDENTIALS_FILE

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Job Tracker",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Minimal custom CSS — just enough to make the status badges readable
st.markdown(
    """
<style>
  .status-badge {
    padding: 2px 10px;
    border-radius: 12px;
    font-size: 0.8em;
    font-weight: 600;
  }
  div[data-testid="stMetricValue"] { font-size: 1.8rem; }
</style>
""",
    unsafe_allow_html=True,
)

STATUS_COLORS = {
    "Bookmarked": "#6c757d",
    "Applied": "#0d6efd",
    "Phone Screen": "#fd7e14",
    "Interview": "#6f42c1",
    "Offer": "#198754",
    "Rejected": "#dc3545",
    "Withdrawn": "#adb5bd",
    "Ghosted": "#495057",
}


# ---------------------------------------------------------------------------
# Sidebar — navigation
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("📋 Job Tracker")
    st.divider()
    page = st.radio(
        "Navigate",
        ["Dashboard", "Applications", "Add Application", "Import from Gmail"],
        label_visibility="collapsed",
    )
    st.divider()

    counts = db.status_counts()
    st.caption("**Pipeline**")
    for status, count in counts.items():
        if count:
            color = STATUS_COLORS.get(status, "#888")
            st.markdown(
                f'<span style="color:{color}">●</span> {status}: **{count}**',
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------------
# Helper: edit/add form (shared between Add and Edit flows)
# ---------------------------------------------------------------------------


def application_form(
    key_prefix: str,
    defaults: JobApplication | None = None,
) -> JobApplication | None:
    """
    Render a form and return a JobApplication if submitted, else None.
    Uses key_prefix to avoid Streamlit widget key collisions.
    """
    d = defaults

    with st.form(key=f"form_{key_prefix}"):
        col1, col2 = st.columns(2)

        with col1:
            company = st.text_input("Company *", value=d.company if d else "")
            role = st.text_input("Role *", value=d.role if d else "")
            url = st.text_input("Job URL", value=d.url if d else "")

        with col2:
            status_options = [s.value for s in ApplicationStatus]
            status_index = (
                status_options.index(d.status.value)
                if d
                else status_options.index("Applied")
            )
            status = st.selectbox("Status", status_options, index=status_index)
            date_str = st.date_input(
                "Date Applied",
                value=date.fromisoformat(d.date_applied) if d else date.today(),
            )
            sal_col1, sal_col2 = st.columns(2)
            with sal_col1:
                salary_min = st.number_input(
                    "Salary Min ($)",
                    min_value=0,
                    step=5000,
                    value=d.salary_min or 0 if d else 0,
                )
            with sal_col2:
                salary_max = st.number_input(
                    "Salary Max ($)",
                    min_value=0,
                    step=5000,
                    value=d.salary_max or 0 if d else 0,
                )

        notes = st.text_area("Notes", value=d.notes or "" if d else "", height=100)

        submitted = st.form_submit_button("💾 Save", use_container_width=True)

    if submitted:
        if not company or not role:
            st.error("Company and Role are required.")
            return None

        app = JobApplication(
            id=d.id
            if d
            else JobApplication.__dataclass_fields__["id"].default_factory(),
            company=company.strip(),
            role=role.strip(),
            status=ApplicationStatus(status),
            date_applied=date_str.isoformat(),
            url=url.strip() or None,
            salary_min=int(salary_min) if salary_min else None,
            salary_max=int(salary_max) if salary_max else None,
            notes=notes.strip() or None,
            source_email_id=d.source_email_id if d else None,
        )
        return app

    return None


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

# ── Dashboard ───────────────────────────────────────────────────────────────
if page == "Dashboard":
    st.header("Dashboard")
    apps = db.load_all()

    if not apps:
        st.info("No applications tracked yet. Add one manually or import from Gmail.")
        st.stop()

    total = len(apps)
    active_statuses = {"Applied", "Phone Screen", "Interview"}
    active = sum(1 for a in apps if a.status.value in active_statuses)
    offers = sum(1 for a in apps if a.status == ApplicationStatus.OFFER)

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total", total)
    m2.metric("Active", active)
    m3.metric("Offers", offers)
    response_rate = (
        round(
            sum(1 for a in apps if a.status.value not in {"Applied", "Bookmarked"})
            / total
            * 100
        )
        if total
        else 0
    )
    m4.metric("Response Rate", f"{response_rate}%")

    st.divider()

    # Status breakdown bar chart
    counts = db.status_counts()
    df_counts = pd.DataFrame(
        [(k, v) for k, v in counts.items() if v > 0],
        columns=["Status", "Count"],
    )
    if not df_counts.empty:
        st.bar_chart(df_counts.set_index("Status"))

    # Recent activity
    st.subheader("Recent Activity")
    recent = sorted(apps, key=lambda a: a.last_updated, reverse=True)[:10]
    for a in recent:
        color = STATUS_COLORS.get(a.status.value, "#888")
        st.markdown(
            f'<span style="color:{color}">●</span> **{a.company}** — {a.role} '
            f'<span style="color:#888; font-size:0.85em">'
            f"({a.status.value}, updated {a.last_updated})</span>",
            unsafe_allow_html=True,
        )


# ── Applications ─────────────────────────────────────────────────────────────
elif page == "Applications":
    st.header("Applications")
    apps = db.load_all()

    if not apps:
        st.info("No applications yet.")
        st.stop()

    # Filters
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        search = st.text_input("🔍 Search company or role", "")
    with col2:
        all_statuses = ["All"] + [s.value for s in ApplicationStatus]
        filter_status = st.selectbox("Filter by status", all_statuses)
    with col3:
        sort_by = st.selectbox("Sort by", ["Date Applied", "Company", "Last Updated"])

    # Apply filters
    filtered = apps
    if search:
        q = search.lower()
        filtered = [
            a for a in filtered if q in a.company.lower() or q in a.role.lower()
        ]
    if filter_status != "All":
        filtered = [a for a in filtered if a.status.value == filter_status]

    sort_key = {
        "Date Applied": lambda a: a.date_applied,
        "Company": lambda a: a.company.lower(),
        "Last Updated": lambda a: a.last_updated,
    }[sort_by]
    filtered.sort(key=sort_key, reverse=(sort_by != "Company"))

    st.caption(f"Showing {len(filtered)} of {len(apps)} applications")
    st.divider()

    # Per-application expanders
    for app in filtered:
        color = STATUS_COLORS.get(app.status.value, "#888")
        label = (
            f'<span style="color:{color}">●</span> '
            f"**{app.company}** — {app.role} &nbsp;"
            f'<span style="font-size:0.8em; color:#888">'
            f"{app.status.value} · {app.date_applied}</span>"
        )

        with st.expander(f"{app.company} — {app.role}  [{app.status.value}]"):
            ec1, ec2 = st.columns(2)
            with ec1:
                st.write(f"**Status:** {app.status.value}")
                st.write(f"**Date Applied:** {app.date_applied}")
                st.write(f"**Salary:** {app.salary_display}")
                if app.url:
                    st.write(f"**URL:** [{app.url}]({app.url})")
            with ec2:
                if app.notes:
                    st.write(f"**Notes:** {app.notes}")
                st.write(f"**Last Updated:** {app.last_updated}")
                st.write(f"**ID:** `{app.id}`")

            act1, act2, act3 = st.columns([1, 1, 4])

            # Quick status update
            with act1:
                new_status = st.selectbox(
                    "Update status",
                    [s.value for s in ApplicationStatus],
                    index=[s.value for s in ApplicationStatus].index(app.status.value),
                    key=f"status_{app.id}",
                    label_visibility="collapsed",
                )
                if new_status != app.status.value:
                    if st.button("Apply", key=f"apply_{app.id}"):
                        app.status = ApplicationStatus(new_status)
                        db.update(app)
                        st.rerun()

            # Delete
            with act2:
                if st.button("🗑️ Delete", key=f"del_{app.id}"):
                    db.delete(app.id)
                    st.rerun()


# ── Add Application ──────────────────────────────────────────────────────────
elif page == "Add Application":
    st.header("Add Application")
    result = application_form("add")
    if result:
        db.add(result)
        st.success(f"Added **{result.company} — {result.role}**")
        st.balloons()


# ── Import from Gmail ────────────────────────────────────────────────────────
elif page == "Import from Gmail":
    st.header("Import from Gmail")

    st.info(
        "This will fetch recent job-related emails from Gmail, "
        "extract application data using Claude, and let you "
        "confirm before saving anything.",
        icon="ℹ️",
    )

    # Check credentials file exists
    if not CREDENTIALS_FILE.exists():
        st.error(
            f"Google OAuth credentials not found at `{CREDENTIALS_FILE}`.\n\n"
            "**Setup:**\n"
            "1. Go to [Google Cloud Console](https://console.cloud.google.com)\n"
            "2. Create a project → Enable Gmail API\n"
            "3. Create OAuth2 credentials (Desktop app)\n"
            "4. Download JSON → save as `credentials/google_credentials.json`\n"
            "5. Add your Gmail address as a test user under OAuth consent screen"
        )
        st.stop()

    max_emails = st.slider("Max emails to scan", 1, 50, 5)

    if st.button("📬 Fetch & Extract", use_container_width=True):
        with st.spinner("Connecting to Gmail and running extraction…"):
            try:
                candidates = gmail_parser.import_from_gmail(max_emails)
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
