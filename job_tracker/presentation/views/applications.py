from streamlit.logger import get_logger

from job_tracker import db
import streamlit as st
from job_tracker.models import ApplicationStatus, JobApplication

logger = get_logger(__name__)


def load_applications():
    return db.load_all()


def filter_applications(
    apps: list[JobApplication],
    search_query: str | None,
    status_filter: str,
    sort_by: str,
):
    filtered = apps
    if search_query:
        q = search_query.lower()
        filtered = [
            app for app in filtered if q in app.company.lower() or q in app.role.lower()
        ]
    if status_filter != "All":
        filtered = [app for app in filtered if app.status.value == status_filter]

    sort_key_map = {
        "Date Applied": lambda a: a.date_applied,
        "Company": lambda a: a.company.lower(),
        "Last Updated": lambda a: a.last_updated,
    }
    filtered.sort(key=sort_key_map[sort_by], reverse=(sort_by != "Company"))
    return filtered


def display_application(app: JobApplication):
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

        update_status(app)
        delete_application(app)


def update_status(app: JobApplication):
    new_status_index = [s.value for s in ApplicationStatus].index(app.status.value)
    new_status = st.selectbox(
        "Update status",
        [s.value for s in ApplicationStatus],
        index=new_status_index,
        key=f"status_{app.id}",
        label_visibility="collapsed",
    )
    if new_status != app.status.value and st.button("Apply", key=f"apply_{app.id}"):
        app.status = ApplicationStatus(new_status)
        db.update(app)
        st.rerun()


def delete_application(app: JobApplication):
    if st.button("🗑 Delete", key=f"del_{app.id}"):
        db.delete(app.id)
        st.rerun()


def render():
    st.title("Applications")
    apps = load_applications()
    if not apps:
        st.info("No applications yet.")
        return

    # Filters
    col1, col2, col3 = st.columns([2, 2, 1])
    with col1:
        search_query = st.text_input("🔍 Search company or role", "")
    with col2:
        all_statuses = ["All"] + [s.value for s in ApplicationStatus]
        status_filter = st.selectbox("Filter by status", all_statuses)
    with col3:
        sort_by = st.selectbox("Sort by", ["Date Applied", "Company", "Last Updated"])

    filtered_apps = filter_applications(apps, search_query, status_filter, sort_by)

    st.caption(f"Showing {len(filtered_apps)} of {len(apps)} applications")
    st.divider()

    for app in filtered_apps:
        display_application(app)
