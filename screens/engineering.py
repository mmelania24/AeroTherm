"""ENGINEERING CENTER: the detailed thermodynamic models, investigations, validation, technical graphs,
comparison tools, engineering documents and the professor demonstration, gathered in one hub."""
from __future__ import annotations

import streamlit as st

from viz import ui

ss = st.session_state
ui.page_header("Engineering Center", "Go deeper: every model, balance, study and check behind the game.",
               icon="")
st.markdown("Everything here uses the same simulation as the game. Engineering mode (top bar) also turns on the full "
            "equations everywhere else.")

ITEMS = [
    ("lab", "Thermodynamic models", "Compressor (SSSF), aftercooler (SSSF), tank (USUF/transient), valves and the "
     "pneumatic catapult, with energy and entropy balances.", ":material/thermostat:"),
    ("investigations", "Investigations", "Eight reproducible parameter studies (pressure ratio, efficiency, heat transfer, "
     "aftercooler, payload, ambient, throttle strategy).", ":material/query_stats:"),
    ("validation", "Validation", "Analytical solutions, course worked examples, conservation residuals and convergence "
     "order, run live.", ":material/verified:"),
    ("tunnel", "Technical graphs", "Wind tunnel and test stand: power-required curves, propeller thrust, drag polar.",
     ":material/air:"),
    ("compare", "Comparison tools", "What-if on the Category 6 rig and side-by-side saved cases and aircraft.",
     ":material/compare_arrows:"),
    ("debrief", "Flight recorder & debrief", "Replays, energy ledgers, temperature histories and the browser-versus-Python "
     "replay agreement.", ":material/monitoring:"),
    ("docs", "Engineering documents", "Model derivations, assumptions, validation report and the requirements checklist.",
     ":material/description:"),
    ("demo", "Professor demonstration", "A guided ten-step, five-minute tour with live calculations.", ":material/school:"),
    ("learn_ref", "Course reference", "The six-step method, course worked examples reproduced by the engine, cheat-sheet checks "
     "and the glossary.", ":material/menu_book:"),
]
for row in (ITEMS[:3], ITEMS[3:6], ITEMS[6:]):
    cols = st.columns(3)
    for c, (k, t, d, icon) in zip(cols, row):
        with c:
            with st.container(key=f"tile_eng_{k}"):
                st.markdown(f'<div class="at-tile"><div class="at-tile-t">{t}</div><div class="at-tile-d">{d}</div></div>',
                            unsafe_allow_html=True)
                if st.button(t, key=f"eng_go_{k}", icon=icon, width="stretch"):
                    st.switch_page(ss["_pages"][k])
