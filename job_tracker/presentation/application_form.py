from datetime import date

import streamlit as st
from job_tracker.models import JobApplication, ApplicationStatus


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
