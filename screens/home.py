"""MAIN MENU: 3D hangar with the active aircraft, first-time welcome, and the seven primary destinations."""
from __future__ import annotations

import streamlit as st

from components.menu_scene import menu_scene
from game import garage
from game.catalog import CATALOG
from game.missions import FLIGHT_MISSIONS
from viz import ui

ss = st.session_state
act = garage.active(ss)
stt = garage.stats(ss.build)
info = {s: dict(name=CATALOG[s][pid]["name"], purpose=CATALOG[s][pid].get("purpose", ""))
        for s, pid in ss.build.items() if s in CATALOG and pid}
if ss.build.get("payload_kg"):
    info["payload"] = dict(name=f"Payload {ss.build['payload_kg']:.2f} kg", purpose="Cargo carried in the payload bay.")
menu_scene(garage.geometry(ss.build, act["livery"]), stt, info)

# ---------------- first-time welcome (P5) ----------------
if not ss.get("tutorial_seen") and not ui.tutorial_active():
    with st.container(key="welcome"):
        st.markdown(f'<div class="at-welcome"><span>FIRST ASSIGNMENT</span><p>{ui.INTRO}</p></div>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1.4, 1, 4])
        if b1.button("Begin the first assignment", type="primary", icon=":material/rocket_launch:", key="tut_begin"):
            ui.start_tutorial()
            st.switch_page(ss["_pages"]["hangar"])
        if b2.button("Skip the tutorial", key="tut_skip_all", help="You can replay it any time from Help."):
            ss.tutorial_seen = True
            st.rerun()

# ---------------- the seven primary destinations ----------------
done = sum(1 for m in ss.mission_results.values() if m.get("success"))
n_l = len(ss.get("lessons_done", {}))
tk = ss.get("tank_for_launch")
status = {
    "campaign": f"{done} of {len(FLIGHT_MISSIONS) + 1} missions complete",
    "hangar": (f"{act['name']}: complete" if stt["complete"] else f"{act['name']}: {stt['done']}/{stt['total']} parts installed"),
    "flight": ("Ready: " + act["name"]) if stt.get("ready") else ("Fly anyway: check the hangar" if stt["complete"] else "Finish your build first"),
    "learn": f"{n_l} of 14 lessons completed",
    "lab": (f"Catapult tank charged: {tk['P'] / 1e3:.0f} kPa" if tk else "Charge the catapult tank"),
    "garage": f"{len(ss.garage)} saved aircraft · active: {act['name']}",
    "engineering": "Models · investigations · validation · documents",
}
TILES = [
    ("campaign", "1", "Start Campaign", "Story missions: deliveries, races, heat waves, emergencies.", ":material/flag:"),
    ("hangar", "2", "Build Your Aircraft", "Assemble it piece by piece. Every part changes the numbers.", ":material/build:"),
    ("flight", "3", "Free Flight", "Take your aircraft up. Press T for Thermal Vision.", ":material/flight_takeoff:"),
    ("learn", "4", "Interactive Lessons", "Small experiments: predict, test, understand.", ":material/science:"),
    ("lab", "5", "Experiment Lab", "Compressor, aftercooler and tank: charge the catapult.", ":material/compress:"),
    ("garage", "6", "My Aircraft", "Your saved designs, progress and achievements.", ":material/garage_home:"),
    ("engineering", "7", "Engineering Center", "Full models, validation, investigations, documents.", ":material/engineering:"),
]


def tile(k, num, title, desc, icon):
    with st.container(key=f"tile_{k}"):
        st.markdown(f'<div class="at-tile"><div class="at-tile-n">{num}</div><div class="at-tile-t">{title}</div>'
                    f'<div class="at-tile-d">{desc}</div><div class="at-tile-s">{status[k]}</div></div>', unsafe_allow_html=True)
        if st.button(title, key=f"go_{k}", icon=icon, width="stretch"):
            if k == "flight":
                ss.flight_mission = "FREE"
            st.switch_page(ss["_pages"][k])


row1 = st.columns(4)
for c, t in zip(row1, TILES[:4]):
    with c:
        tile(*t)
row2 = st.columns([1, 1, 1, 1])
for c, t in zip(row2[:3], TILES[4:]):
    with c:
        tile(*t)
with row2[3]:
    with st.container(key="tile_demo"):
        st.markdown('<div class="at-tile alt"><div class="at-tile-n">★</div><div class="at-tile-t">Professor Demo</div>'
                    '<div class="at-tile-d">A guided five-minute tour of every requirement, with live calculations.</div>'
                    '<div class="at-tile-s">10 steps · about 5 minutes</div></div>', unsafe_allow_html=True)
        if st.button("Professor Demo", key="go_demo", icon=":material/school:", width="stretch"):
            st.switch_page(ss["_pages"]["demo"])
