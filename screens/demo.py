"""PROFESSOR DEMO MODE: a guided five-minute tour with presets."""
from __future__ import annotations

import copy

import streamlit as st

from game.catalog import DEFAULT_BUILD

ss = st.session_state
st.markdown("## Professor Demo Mode (≈ 5 minutes)")
if st.button("Load the demo state (default trainer, standard lab rig)", type="primary"):
    ss.build = copy.deepcopy(DEFAULT_BUILD)
    ss.fill_overrides = {}
    ss.tank_for_launch = dict(P=800e3, T=298.15, V=0.005, source="demo preset")
    ss.flight_mission = "M1"
    st.success("Demo state loaded.")
steps = [
    ("0:00", "Hangar", "hangar", "Drag a part (e.g. the 500 W motor) onto the motor slot: mass, CG, T/W and the thermal preview update. "
     "Point out the CG/neutral-point markers and the pre-flight checklist."),
    ("0:45", "Thermo Lab → Animated system", "lab", "Run the default fill. Show the SSSF badges (compressor, aftercooler) vs the transient "
     "tank, toggle Thermal Vision in the P&ID, scrub the time bar."),
    ("1:30", "Thermo Lab → Energy balance & Show Me the Math", "lab", "Show the USUF table with the residual (~1e-6), then open the "
     "compressor worked solution (six-step course method, live substitution)."),
    ("2:15", "Thermo Lab → Mission 2 & Catapult", "lab", "Attempt Mission 2 with ε = 0.9, η = 0.92, P_cut = 760 kPa (succeeds), then "
     "fire the catapult: launch speed from the tank's boundary work."),
    ("3:00", "Fly → Mission 1", "flight", "Take off (W to add throttle, DOWN arrow to rotate), press T for Thermal Vision, X for the "
     "X-Ray control volumes, C for the cockpit camera. End the flight."),
    ("4:00", "Recorder & Debrief", "debrief", "Energy ledger Sankey, temperature histories, JS-vs-Python replay agreement."),
    ("4:30", "Validation", "validation", "All checks pass live: analytical solutions, course examples X4 / Ex. 5 / Sample 15, "
     "conservation residuals, convergence order."),
]
for t, title, pg, what in steps:
    with st.container(border=True):
        c1, c2 = st.columns([5, 1])
        c1.markdown(f"**{t} · {title}**  \n{what}")
        c2.page_link(ss["_pages"][pg], label="Open")
