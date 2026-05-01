from streamlit.logger import get_logger

from job_tracker import db
import streamlit as st

from job_tracker.models import ApplicationStatus
from job_tracker.presentation.app import STATUS_COLORS

logger = get_logger(__name__)


st.set_page_config(page_title="Applications", layout="wide")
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
    filtered = [a for a in filtered if q in a.company.lower() or q in a.role.lower()]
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
            st.write(f"**Salary:** `{app.salary_display}`")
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
