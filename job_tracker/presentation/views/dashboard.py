from streamlit.logger import get_logger
from job_tracker import db
import pandas as pd
import streamlit as st
from job_tracker.models import ApplicationStatus, JobApplication
from job_tracker.presentation.constants import STATUS_COLORS

logger = get_logger(__name__)


def load_job_applications() -> list:
    """
    Load all tracked job applications from the database.
    If no applications are found, raise a ValueError.
    """
    apps = db.load_all()
    if not apps:
        raise ValueError("No job applications tracked yet.")
    return apps


def count_application_statuses(apps: list[JobApplication]) -> pd.DataFrame:
    """
    Count the occurrences of each application status and return as a DataFrame.
    Filter out statuses with zero occurrences.
    """
    counts = db.status_counts()
    df_counts = pd.DataFrame(
        [(k, v) for k, v in counts.items() if v > 0],
        columns=["Status", "Count"],
    )
    return df_counts


def format_job_activity(job_app: JobApplication) -> str:
    """
    Format job application activity string with appropriate colors and styles.
    """
    color = STATUS_COLORS.get(job_app.status, "#888")
    formatted_activity = f'<span style="color:{color}">●</span> **{job_app.company}** — {job_app.role} <span style="color:#888; font-size:0.85em">({job_app.status}, updated{job_app.last_updated})</span>'
    return formatted_activity


def get_metrics(apps: list[JobApplication]) -> tuple[int, int, int]:
    """
    Calculate and return total applications, active applications, and offers.
    """
    total = len(apps)
    active_statuses = {
        ApplicationStatus.APPLIED,
        ApplicationStatus.PHONE_SCREEN,
        ApplicationStatus.INTERVIEW,
    }
    active = sum(app.status in active_statuses for app in apps)
    offers = sum(app.status == ApplicationStatus.OFFER for app in apps)
    return total, active, offers


def display_metrics(
    total: int, active: int, offers: int, apps: list[JobApplication]
) -> None:
    """
    Display metrics using Streamlit columns.
    """
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Applications", total)
    m2.metric("Active Applications", active)
    m3.metric("Offers Received", offers)
    response_rate = calculate_response_rate(total, apps) if total else 0
    m4.metric("Response Rate", f"{response_rate}%")


def calculate_response_rate(total: int, apps: list[JobApplication]) -> float:
    """
    Calculate and return the response rate as a percentage.
    Raise ValueError if no applications are tracked yet.
    """
    if not apps:
        raise ValueError("No job applications tracked yet.")

    response_rate = round(
        sum(
            1
            for app in apps
            if app.status
            not in {ApplicationStatus.APPLIED, ApplicationStatus.BOOKMARKED}
        )
        / total
        * 100
    )
    return response_rate


def display_recent_activity(recent_apps: list[JobApplication]) -> None:
    """
    Display recent job application activities using Streamlit Markdown.
    """
    st.subheader("Recent Job Application Activities")
    for job_app in recent_apps:
        formatted_activity = format_job_activity(job_app)
        st.markdown(formatted_activity, unsafe_allow_html=True)


def render() -> None:
    """
    Render the job application dashboard with metrics, bar chart, and recent activity.
    """
    st.title("Job Application Dashboard")
    st.set_page_config(page_title="Dashboard", layout="wide")

    apps = load_job_applications()

    total, active, offers = get_metrics(apps)
    display_metrics(total, active, offers, apps)

    df_counts = count_application_statuses(apps)
    if not df_counts.empty:
        st.bar_chart(df_counts.set_index("Status"))

    recent_apps = apps[:10]
    display_recent_activity(recent_apps)
