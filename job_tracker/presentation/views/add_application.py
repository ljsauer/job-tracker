import streamlit as st
from streamlit.logger import get_logger

from job_tracker import db
from job_tracker.presentation.application_form import application_form

logger = get_logger(__name__)


def render():
    st.title("Add Application")
    st.set_page_config(page_title="Add Application", layout="wide")
    result = application_form("add")
    if result:
        db.add(result)
        st.success(f"Added **{result.company} — {result.role}**")
        st.balloons()
