"""
AEROTHERM — Interactive Aircraft Engineering & Thermodynamics Flight Simulator
AME 310 Engineering Thermodynamics I (USC) — Category 6: SSSF devices + transient systems.

Run:  streamlit run app.py
Architecture:  engine/ (pure-Python thermodynamic + flight models, unit tested)
               game/   (catalog, garage, missions, scoring, session state)
               viz/    (plots, Show-Me-the-Math panels, UI helpers, theme)
               components/ (browser components: 3D menu hangar, aircraft builder, flight simulator, Category 6 animator)
               screens/ (Streamlit pages; not named pages/ to avoid Streamlit's legacy auto-navigation)
"""
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="AEROTHERM", page_icon="✈", layout="wide", initial_sidebar_state="collapsed")

from game import state, garage  # noqa: E402
from viz import ui  # noqa: E402

state.init()
garage.init(st.session_state)
ss = st.session_state
ss.setdefault("mode", "beginner")             # first-time players start in Beginner mode
st.markdown(f"<style>{(Path(__file__).parent / 'viz' / 'theme.css').read_text()}</style>", unsafe_allow_html=True)

P = "screens/"
PAGES = {
    # main menu items
    "home": st.Page(P + "home.py", title="Main Menu", default=True),
    "campaign": st.Page(P + "missions.py", title="Campaign", url_path="campaign"),
    "hangar": st.Page(P + "hangar.py", title="Build Your Aircraft", url_path="hangar"),
    "flight": st.Page(P + "flight.py", title="Free Flight", url_path="flight"),
    "learn": st.Page(P + "learn.py", title="Interactive Lessons", url_path="learn"),
    "lab": st.Page(P + "lab.py", title="Experiment Lab", url_path="lab"),
    "garage": st.Page(P + "garage.py", title="My Aircraft", url_path="garage"),
    "engineering": st.Page(P + "engineering.py", title="Engineering Center", url_path="engineering"),
    # reached from the menu items
    "debrief": st.Page(P + "debrief.py", title="Flight Debrief", url_path="debrief"),
    "compare": st.Page(P + "compare.py", title="Comparison & What-If", url_path="compare"),
    "tunnel": st.Page(P + "tunnel.py", title="Wind Tunnel & Design Testing", url_path="tunnel"),
    "investigations": st.Page(P + "investigations.py", title="Investigations", url_path="investigations"),
    "validation": st.Page(P + "validation.py", title="Engineering Validation", url_path="validation"),
    "docs": st.Page(P + "docs.py", title="Engineering Documents", url_path="docs"),
    "learn_ref": st.Page(P + "learn_reference.py", title="Course Reference", url_path="course-reference"),
    "demo": st.Page(P + "demo.py", title="Professor Demo Mode", url_path="demo"),
    "settings": st.Page(P + "settings.py", title="Settings & Controls", url_path="settings"),
}
PAGES["missions"] = PAGES["campaign"]          # older links
ss["_pages"] = PAGES
nav = st.navigation([v for k, v in PAGES.items() if k != "missions"], position="hidden")
BY_URL = {v.url_path: k for k, v in PAGES.items() if k != "missions"}
page_key = BY_URL.get(nav.url_path, "home")
ss["_page_key"] = page_key

# ---- navigation history (Back) ----
hist = ss.setdefault("nav_hist", [])
if not hist or hist[-1] != nav.url_path:
    hist.append(nav.url_path)
    del hist[:-40]

# ---- top bar: Home · Back · mode · Show Me the Math · Settings · Help (identical on every screen) ----
with st.container(key="at_topbar"):
    c = st.columns([2.3, 0.9, 0.9, 2.6, 1.9, 1.0, 0.9], vertical_alignment="center")
    c[0].markdown('<div class="at-brand">AERO<span>THERM</span></div>', unsafe_allow_html=True)
    c[1].page_link(PAGES["home"], label="Home", icon=":material/home:")
    if c[2].button("Back", icon=":material/arrow_back:", key="nav_back", disabled=len(hist) < 2,
                   help="Return to the previous screen"):
        hist.pop()
        st.switch_page(PAGES[BY_URL.get(hist[-1], "home")])
    md = c[3].segmented_control("Mode", ["Beginner", "Engineering"], default="Beginner" if ui.mode() == "beginner" else "Engineering",
                                key="mode_seg", label_visibility="collapsed",
                                help="Beginner: plain language, guidance and simplified instruments. Engineering: full "
                                     "equations, balances, numerical methods and validation. Same simulation either way.")
    if md:
        ss.mode = md.lower()
    c[4].toggle("Show Me the Math", key="show_math", disabled=ui.eng(),
                help="Opens every equation panel with live substitutions. Always on in Engineering mode.")
    c[5].page_link(PAGES["settings"], label="Settings", icon=":material/settings:")
    with c[6].popover("Help", icon=":material/help:"):
        st.markdown(f"**{ui.PAGE_NAMES.get(page_key, 'This screen')}**  \n{ui.help_text(page_key)}")
        if st.button("Replay the tutorial", key="help_tut", icon=":material/school:"):
            ui.start_tutorial()
            st.switch_page(PAGES["hangar"])
        st.page_link(PAGES["settings"], label="All keyboard controls", icon=":material/keyboard:")

ui.tutorial_banner(page_key)
nav.run()
