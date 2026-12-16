"""
AEROTHERM — Interactive Aircraft Engineering & Thermodynamics Flight Simulator
AME 310 Engineering Thermodynamics I (USC) — Category 6: SSSF devices + transient systems.

Run:  streamlit run app.py
Architecture:  engine/ (pure-Python thermodynamic + flight models, unit tested)
               game/   (catalog, missions, scoring, session state)
               viz/    (plots, Show-Me-the-Math panels, theme)
               components/ (browser components: 3D flight simulator, Category 6 animator, hangar builder)
               screens/ (Streamlit pages; not named pages/ to avoid Streamlit's legacy auto-navigation)
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="AEROTHERM", page_icon="✈", layout="wide", initial_sidebar_state="collapsed")

from game import state  # noqa: E402

state.init()
st.markdown(f"<style>{(Path(__file__).parent / 'viz' / 'theme.css').read_text()}</style>", unsafe_allow_html=True)

P = "screens/"
PAGES = {
    "home": st.Page(P + "home.py", title="Hangar Menu", default=True),
    "hangar": st.Page(P + "hangar.py", title="Aircraft Hangar — Build"),
    "lab": st.Page(P + "lab.py", title="Thermodynamics Lab (Compressor + Tank)"),
    "flight": st.Page(P + "flight.py", title="Flight Simulator"),
    "missions": st.Page(P + "missions.py", title="Mission Campaign"),
    "debrief": st.Page(P + "debrief.py", title="Flight Recorder & Debrief"),
    "compare": st.Page(P + "compare.py", title="Comparison & What-If"),
    "tunnel": st.Page(P + "tunnel.py", title="Wind Tunnel & Design Testing"),
    "investigations": st.Page(P + "investigations.py", title="Investigations"),
    "learn": st.Page(P + "learn.py", title="Learn Mode"),
    "validation": st.Page(P + "validation.py", title="Engineering Validation"),
    "demo": st.Page(P + "demo.py", title="Professor Demo Mode"),
    "settings": st.Page(P + "settings.py", title="Settings & Controls"),
}
st.session_state["_pages"] = PAGES
nav = st.navigation(list(PAGES.values()), position="hidden")

# ---- custom top navigation (grouped) ----
st.markdown('<div class="at-nav"><div><div class="at-brand">AERO<span>THERM</span></div>'
            '<div class="at-sub">Aircraft engineering · thermodynamics · flight</div></div></div>', unsafe_allow_html=True)
groups = [("BUILD", ["home", "hangar", "tunnel"]), ("OPERATE & FLY", ["lab", "flight", "missions", "debrief"]),
          ("ANALYZE", ["compare", "investigations", "validation"]), ("LEARN & PRESENT", ["learn", "demo", "settings"])]
cols = st.columns([3, 4.2, 3.9, 3])
LABELS = {"home": "Menu", "hangar": "Hangar", "tunnel": "Tunnel", "lab": "Lab", "flight": "Fly",
          "missions": "Missions", "debrief": "Recorder", "compare": "Compare", "investigations": "Investigations",
          "validation": "Validation", "learn": "Learn", "demo": "Demo", "settings": "Settings"}
for c, (g, keys) in zip(cols, groups):
    with c:
        st.caption(g)
        sub = st.columns(len(keys))
        for s_, k in zip(sub, keys):
            s_.page_link(PAGES[k], label=LABELS[k])
nav.run()
