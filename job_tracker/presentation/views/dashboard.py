from streamlit.logger import get_logger

from job_tracker import db
import pandas as pd
import streamlit as st

from job_tracker.models import ApplicationStatus
from job_tracker.presentation.constants import STATUS_COLORS

logger = get_logger(__name__)


def render():
    st.title("Dashboard")
    st.set_page_config(page_title="Dashboard", layout="wide")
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
