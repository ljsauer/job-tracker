"""
Job Application Tracker — Streamlit UI

Run with:
    streamlit run app.py
"""

import streamlit as st
from streamlit.logger import get_logger

from job_tracker import db

logger = get_logger(__name__)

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
