"""
Job Application Tracker — Streamlit UI

Run with:
    streamlit run app.py
"""

import streamlit as st
from job_tracker.presentation.views import (
    dashboard,
    applications,
    add_application,
    import_from_gmail,
)

from job_tracker.presentation.constants import STATUS_COLORS
from streamlit.logger import get_logger

from job_tracker import db

logger = get_logger(__name__)

PAGE_MAP = {
    "Dashboard": dashboard.render,
    "Applications": applications.render,
    "Add Application": add_application.render,
    "Import from Gmail": import_from_gmail.render,
}

st.set_page_config(page_title="Job Tracker", layout="wide")

with st.sidebar:
    st.title("📋 Job Tracker")
    st.divider()
    page = st.radio(
        "Navigate",
        list(PAGE_MAP.keys()),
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

PAGE_MAP[page]()
