"""MY AIRCRAFT: saved aircraft (make active, edit, rename, duplicate, delete), side-by-side comparison,
progress and achievements."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from game import garage, progress
from viz import ui

ss = st.session_state
ui.page_header("My Aircraft", "Choose which aircraft you fly, and compare your designs.")


def fmt(v, d=1, unit=""):
    return "—" if v is None else f"{v:.{d}f}{(' ' + unit) if unit else ''}"


tab_a, tab_c, tab_p = st.tabs(["Hangar bay", "Compare designs", "Progress & achievements"])

with tab_a:
    cols = st.columns(3)
    for i, a in enumerate(list(ss.garage)):
        s = garage.stats(a["build"])
        lv = a["livery"]
        is_act = a["id"] == ss.active_id
        with cols[i % 3]:
            with st.container(border=True, key=f"ac_{a['id']}"):
                st.markdown(
                    f'<div style="display:flex;gap:4px;margin-bottom:6px">' +
                    "".join(f'<div style="flex:1;height:8px;border-radius:3px;background:{lv[k]}"></div>' for k in ("primary", "secondary", "accent")) +
                    f'</div><div style="font:12px Menlo,monospace;color:#38c6f4">{lv.get("number", "")}</div>'
                    f'<div style="font-size:19px;font-weight:700;color:#fff">{a["name"]}{" · ACTIVE" if is_act else ""}</div>',
                    unsafe_allow_html=True)
                if s["complete"]:
                    st.markdown(f'<div class="at-stat"><span>Mass</span><b>{fmt(s["mass"], 2, "kg")}</b></div>'
                                f'<div class="at-stat"><span>Endurance (model)</span><b>{fmt(s.get("endurance_min"), 0, "min")}</b></div>'
                                f'<div class="at-stat"><span>Stall / top speed</span><b>{fmt(s.get("V_stall"), 1)} / {fmt(s.get("V_max"), 1, "m/s")}</b></div>'
                                f'<div class="at-stat"><span>Pre-flight checks</span><b>{"all pass" if s.get("ready") else "attention needed"}</b></div>',
                                unsafe_allow_html=True)
                else:
                    st.markdown(f'<div class="at-stat"><span>Build progress</span><b>{s["done"]}/{s["total"]} required parts</b></div>',
                                unsafe_allow_html=True)
                b1, b2 = st.columns(2)
                if not is_act and b1.button("Make active", key=f"act_{a['id']}", width="stretch"):
                    garage.activate(ss, a["id"]); st.rerun()
                if b2.button("Edit in hangar", key=f"edit_{a['id']}", width="stretch"):
                    garage.activate(ss, a["id"]); st.switch_page(ss["_pages"]["hangar"])
                with st.expander("Rename · duplicate · delete"):
                    nn = st.text_input("Name", a["name"], key=f"nm_{a['id']}", max_chars=24)
                    num = st.text_input("ID number", lv.get("number", ""), key=f"no_{a['id']}", max_chars=8)
                    r1, r2, r3 = st.columns(3)
                    if r1.button("Save", key=f"sv_{a['id']}"):
                        a["name"] = nn.strip() or a["name"]; lv["name"] = a["name"]; lv["number"] = num.strip().upper()
                        st.rerun()
                    if r2.button("Duplicate", key=f"dup_{a['id']}"):
                        garage.duplicate(ss, a["id"]); st.rerun()
                    if r3.button("Delete", key=f"del_{a['id']}", disabled=len(ss.garage) <= 1):
                        garage.remove(ss, a["id"]); st.rerun()
    if st.button("New empty aircraft", icon=":material/add:"):
        garage.add(ss, "New aircraft", garage.EMPTY_BUILD, dict(garage.DEFAULT_LIVERY, number=f"N-{len(ss.garage) + 1:02d}"))
        ss.hangar_mode = "scratch"
        st.switch_page(ss["_pages"]["hangar"])

with tab_c:
    names = {a["id"]: a["name"] for a in ss.garage}
    if len(ss.garage) < 2:
        st.info("Save at least two aircraft to compare them (Duplicate one above, or build a new one).")
    else:
        pick = st.multiselect("Aircraft to compare", list(names), default=list(names)[:2], format_func=names.get, max_selections=4)
        rows = []
        for k, label, unit, better, dec in garage.DELTA_KEYS + [("V_cruise", "Cruise speed", "m/s", +1, 1), ("cg_mac", "CG position", "% MAC", 0, 0)]:
            r = {"Quantity": f"{label} [{unit}]"}
            for aid in pick:
                s = garage.stats(next(a for a in ss.garage if a["id"] == aid)["build"])
                v = s.get(k)
                r[names[aid]] = None if v is None else round(v, dec)
            rows.append(r)
        if pick:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
            st.caption("Every number is recalculated from the same engine the simulator uses (steady level-flight model; "
                       "endurance uses 80 % of the battery energy at the best-endurance speed).")

with tab_p:
    progress.render()
