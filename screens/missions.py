"""MISSION CAMPAIGN: seven missions linking the Category 6 rig, the hangar and the flight simulator."""
from __future__ import annotations

import streamlit as st

from game.missions import mission_list, FLIGHT_MISSIONS, LAB_MISSION
from viz.format import badges

ss = st.session_state
st.markdown("## Mission Campaign")
st.markdown(badges("sssf", "trans", "course") + "&nbsp; Each mission has engineering objectives, success criteria and a "
            "score based on real model outputs (efficiency, thermal margin, energy, landing quality). Thresholds were "
            "chosen from verified simulation runs (investigations/verify_missions.py).", unsafe_allow_html=True)

done = sum(1 for m in ss.mission_results.values() if m.get("success"))
st.progress(done / 7, text=f"{done} of 7 missions completed")
for m in mission_list():
    res = ss.mission_results.get(m["id"])
    status = ("✅ completed · best score %.0f" % res["score"]) if res and res.get("success") else ("attempted" if res else "not attempted")
    with st.container(border=True):
        c1, c2 = st.columns([4, 1])
        with c1:
            st.markdown(f"### {m['title']}  \n*{m['difficulty']} · {m['where']} · {status}*")
            st.markdown(m["brief"])
            if m["id"] == "M2":
                st.caption("Score: " + LAB_MISSION["score_text"])
            else:
                M = FLIGHT_MISSIONS[m["id"]]
                st.caption("Objectives: " + " · ".join(M["objectives"]) + "  \nConcepts: " + ", ".join(M["concepts"]) +
                           "  \nScore: " + M["score_text"])
        with c2:
            if m["id"] == "M2":
                st.page_link(ss["_pages"]["lab"], label="Open in Lab →", icon="🧪")
            elif st.button("Fly this mission", key=f"go_{m['id']}", width="stretch"):
                ss.flight_mission = m["id"]
                ss.flight_nonce += 1
                st.switch_page(ss["_pages"]["flight"])
