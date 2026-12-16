"""ENGINEERING DOCUMENTS: the project's model, validation and requirement documents, readable in the app."""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from viz import ui

ROOT = Path(__file__).resolve().parent.parent
DOCS = {
    "Thermodynamic model (equations, assumptions, validity limits)": ROOT / "docs" / "THERMODYNAMIC_MODEL.md",
    "Validation report": ROOT / "docs" / "VALIDATION.md",
    "Assignment requirements checklist": ROOT / "docs" / "REQUIREMENTS_CHECKLIST.md",
    "Project overview (README)": ROOT / "README.md",
}
ui.page_header("Engineering Documents", "Read how every model works and how it was checked.")
avail = {k: v for k, v in DOCS.items() if v.exists()}
if not avail:
    st.info("No documents were found next to the app.")
    st.stop()
pick = st.radio("Document", list(avail), horizontal=False, label_visibility="collapsed")
with st.container(border=True):
    st.markdown(avail[pick].read_text(encoding="utf-8"))
