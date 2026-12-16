"""MISSION CAMPAIGN: a seven-chapter storyline linking the Category 6 rig, the hangar and the flight simulator.
Every mission is always open (nothing academic is locked); the next unfinished one is highlighted."""
from __future__ import annotations

import streamlit as st

from game.missions import FLIGHT_MISSIONS, LAB_MISSION, STORY, mission_list, mission_map_svg
from viz import ui
from viz.format import badges

ss = st.session_state
ui.page_header("Campaign", "Seven chapters as the newest engineer on the team. Each mission tests your aircraft and your "
               "thermodynamics.", icon="")
if ui.eng():                     # engineering context line; Beginner mode keeps the header short
    st.markdown(badges("sssf", "trans", "course") + "&nbsp; Scores come from the real model outputs (efficiency, thermal margin, energy, "
                "landing quality). Thresholds were set from verified simulation runs (investigations/verify_missions.py).",
                unsafe_allow_html=True)

ms = mission_list()
done = sum(1 for m in ss.mission_results.values() if m.get("success"))
st.progress(done / len(ms), text=f"{done} of {len(ms)} missions completed")
nxt = next((m["id"] for m in ms if not (ss.mission_results.get(m["id"]) or {}).get("success")), None)
if nxt:
    ui.callout("next", "Next up", f"{STORY[nxt][0]}: {next(m['title'] for m in ms if m['id'] == nxt)}. Every mission is open: fly "
               "them in any order.")


def objectives_html(mid, res):
    objs = LAB_MISSION["criteria_text"] if mid == "M2" else FLIGHT_MISSIONS[mid]["objectives"]
    if not objs:
        return ""
    ok = bool(res and res.get("success"))
    return "".join(f'<span class="at-obj {"ok" if ok else ""}">{"✓" if ok else "○"} {o}</span>' for o in objs)


def go_fly(mid):
    ss.flight_mission = mid
    ss.flight_nonce += 1


for m in ms:
    mid = m["id"]
    res = ss.mission_results.get(mid)
    status = (f"Completed · best score {res['score']:.0f}/100" if res and res.get("success") else
              (f"Attempted · best score {res['score']:.0f}/100" if res else "Not attempted yet"))
    with st.container(border=True, key=f"mis_{mid}"):
        c1, c2 = st.columns([3.2, 1.3])
        with c1:
            tag = ' <span class="at-next-tag">NEXT UP</span>' if mid == nxt else ""
            st.markdown(f'<div class="at-mis"><div class="ch">{STORY[mid][0].upper()} · {m["difficulty"].upper()} · '
                        f'{"LAB" if m["where"] == "Lab" else "FLIGHT"}{tag}</div><div class="t">{m["title"]}</div>'
                        f'<div class="story">“{STORY[mid][1]}”</div><div class="objs">{objectives_html(mid, res)}</div>'
                        f'<div class="st">{status}</div></div>', unsafe_allow_html=True)
            with st.expander("Full briefing, concepts and scoring"):
                st.markdown(m["brief"])
                if mid == "M2":
                    st.caption("Score: " + LAB_MISSION["score_text"])
                else:
                    M = FLIGHT_MISSIONS[mid]
                    st.caption("Concepts: " + ", ".join(M["concepts"]) + "  \nScore: " + M["score_text"])
        with c2:
            if mid == "M2":
                st.markdown('<div class="at-mis-lab">🧪<br>Compressor → aftercooler → tank<br>(Experiment Lab)</div>', unsafe_allow_html=True)
                st.page_link(ss["_pages"]["lab"], label="Open in the Lab", icon=":material/science:")
            else:
                st.markdown(mission_map_svg(mid), unsafe_allow_html=True)
                st.caption("▲ start · ◯ checkpoints in order · amber = landing zone")
                if st.button("Brief & fly", key=f"go_{mid}", type="primary" if mid == nxt else "secondary", width="stretch",
                             on_click=go_fly, args=(mid,)):
                    st.switch_page(ss["_pages"]["flight"])
