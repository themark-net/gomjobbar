"""Gom-Jobbar operator UI — one surface (Decision 0022).

Run:
    ./run.sh
    uv run --with-editable '.[ui]' streamlit run streamlit_app.py

CLI remains first-class. Never auto-submit. Never write career-ops sacred files.
"""

from __future__ import annotations

import streamlit as st

from gomjobbar.ui.app import run

st.set_page_config(
    page_title="Gom-Jobbar",
    layout="centered",
    initial_sidebar_state="collapsed",
)

run()
