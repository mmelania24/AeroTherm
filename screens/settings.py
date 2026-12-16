"""SETTINGS & CONTROLS: flight controls, Thermal Vision scale, graphics quality, save/load session."""
from __future__ import annotations

import streamlit as st

from game import state
from viz import ui

ss = st.session_state
ui.page_header("Settings", "Flight controls, assists and hints, Thermal Vision scale and graphics quality. Changes "
               "apply immediately and never touch your aircraft or results.")
S = ss.settings
c1, c2 = st.columns(2)
with c1:
    st.markdown("#### Flight controls")
    S["invert"] = st.toggle("Invert pitch (UP arrow = nose up)", S.get("invert", False),
                            help="Default is aircraft convention: pull back (DOWN arrow) = nose up.")
    S["assist"] = st.toggle("Beginner assist (auto-level wings when the stick is centred)", S.get("assist", True))
    S["hints"] = st.toggle("Flight coach hints (short tips that react to what you are doing; each appears once per flight)",
                           S.get("hints", True))
    st.markdown("#### Graphics")
    QOPT = {"auto": "Automatic", "performance": "Performance", "balanced": "Balanced", "high": "High"}
    q0 = {"low": "performance"}.get(S.get("quality", "auto"), S.get("quality", "auto"))
    S["quality"] = st.radio("3D graphics quality", list(QOPT), index=list(QOPT).index(q0 if q0 in QOPT else "auto"),
                            format_func=QOPT.get, horizontal=True,
                            help="Automatic watches the measured frame rate and lowers the render resolution when it stays "
                                 "below 50 fps. Performance: coarse terrain, fewer trees and clouds, 1× resolution. Balanced: "
                                 "medium detail, 1.5×. High: full detail, anti-aliasing, up to 2× (Retina). The physics is "
                                 "identical in every mode: it always runs at a fixed 120 steps per second.")
    S["show_fps"] = st.toggle("Show the frame-rate / performance readout in the simulator", S.get("show_fps", False),
                              help="You can also press I in the simulator. It shows measured frames per second, frame "
                                   "time, draw calls, render resolution and the number of running animation loops.")
with c2:
    st.markdown("#### Thermal Vision colour scale")
    S["thermal_scale"] = st.radio("Scale", ["fixed", "auto"], index=["fixed", "auto"].index(S.get("thermal_scale", "fixed")),
                                  horizontal=True, help="Fixed scale lets you compare flights; auto stretches to the current range.")
    S["t_min"], S["t_max"] = st.slider("Fixed scale range [°C]", -20, 200, (int(S.get("t_min", 0)), int(S.get("t_max", 120))))
st.markdown("""
#### Keyboard reference (flight simulator)
| Key | Action | Key | Action |
|---|---|---|---|
| W / S | throttle up / down | T | Thermal Vision |
| ↓ / ↑ | nose up / nose down (pull / push) | X | Engineering X-Ray (control volumes) |
| ← / → | roll left / right | V | exploded view |
| A / D | rudder & nose-wheel steering | C | camera: chase / cockpit / orbit / inspection |
| B (hold) | wheel brakes | P | pause |
| F | flaps | R | reset |
| G | gear (retractable only) | H | help |
| I | frame-rate / performance readout | | |
| E | arm / disarm motor | SPACE | fire catapult |
""")
st.markdown("#### Save / load your session")
st.download_button("Download session (JSON)", state.export_json().encode(), "aerotherm_session.json", "application/json")
up = st.file_uploader("Load a session file", type=["json"])
if up is not None and st.button("Load session"):
    try:
        state.import_json(up.read().decode())
        st.success("Session loaded.")
    except Exception as e:
        st.error(f"Could not load the file: {e}")
