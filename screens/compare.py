"""COMPARISON & WHAT-IF: overlay saved lab cases and aircraft builds; one-variable what-if on the current lab setup."""
from __future__ import annotations

from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import streamlit as st

from engine.aircraft import build_params, performance_summary
from engine.tank_system import FillConfig, simulate_fill
from engine.solver_guard import SolverWorkLimit
from game import garage
from viz.format import badges, K0
from viz.plots import line, config as pcfg
from viz import ui

ss = st.session_state
ui.page_header("Comparison & What-If", "Put two designs or two rig settings side by side and see exactly what changed.")
st.markdown(badges("sssf", "trans") + "&nbsp; Overlay saved cases, see the differences, and ask “what if I change one thing?”",
            unsafe_allow_html=True)
tabs = st.tabs(["What-If (Category 6)", "Saved lab cases", "Saved aircraft builds"])

with tabs[0]:
    base = FillConfig(**{**asdict(FillConfig()), **ss.fill_overrides})
    VARS = {"Compressor efficiency η_s": ("eta_s", 0.4, 1.0, 0.01), "Aftercooler ε": ("eps_ac", 0.0, 1.0, 0.05),
            "Mass flow ṁ [g/s]": ("m_dot_rated", 0.1, 3.0, 0.05), "Wall hA [W/K]": ("hA", 0.0, 20.0, 0.5),
            "Cut-off pressure [kPa]": ("P_cutoff", 300.0, 1000.0, 10.0), "Ambient temperature [°C]": ("T_amb", -20.0, 50.0, 1.0)}
    v = st.selectbox("Change one variable", list(VARS))
    key, lo, hi, stp = VARS[v]
    cur = getattr(base, key)
    scale = 1e3 if key == "m_dot_rated" else (1e-3 if key == "P_cutoff" else 1.0)
    off = K0 if key == "T_amb" else 0.0
    shown = (cur - off) * scale
    new = st.slider(f"{v} (current lab value {shown:.3g})", lo, hi, float(min(max(shown, lo), hi)), stp)
    new_si = new / scale + off
    if key == "T_amb":
        alt = replace(base, T_amb=new_si, T_in=new_si, T0_tank=new_si)
    else:
        alt = replace(base, **{key: new_si})
    try:
        r0, r1 = simulate_fill(base), simulate_fill(alt)
    except (SolverWorkLimit, ValueError) as e:
        st.error(f"What-if run stopped: {e}")
        r0 = r1 = None
    if r0 is not None:
        a, b = st.columns(2)
        a.plotly_chart(line(r0.t, {"current": r0.data["P"] / 1e3}, "Tank pressure", "t [s]", "kPa abs") .add_scatter(
            x=r1.t, y=r1.data["P"] / 1e3, name="what-if", line=dict(dash="dash")), config=pcfg(), width="stretch")
        b.plotly_chart(line(r0.t, {"current": r0.data["T"] - K0}, "Tank temperature", "t [s]", "°C").add_scatter(
            x=r1.t, y=r1.data["T"] - K0, name="what-if", line=dict(dash="dash")), config=pcfg(), width="stretch")
        keys = [("t_cutoff", "Fill time [s]", 1), ("P_final", "Final P [kPa]", 1e-3), ("T2_max", "T₂,max [°C]", None),
                ("W_elec_total", "Electrical work [kJ]", 1e-3), ("mass_added", "Mass stored [g]", 1e3), ("Q_ac_total", "Aftercooler Q [kJ]", 1e-3),
                ("eta_II", "η_II", 1)]
        rows = []
        for k_, lab, f in keys:
            x0, x1 = r0.summary[k_], r1.summary[k_]
            if x0 is None or x1 is None:
                rows.append(dict(Quantity=lab, Current=x0, WhatIf=x1, Change="—")); continue
            if f is None:
                x0, x1 = x0 - K0, x1 - K0
            else:
                x0, x1 = x0 * f, x1 * f
            rows.append(dict(Quantity=lab, Current=round(x0, 3), WhatIf=round(x1, 3),
                             Change=f"{(x1 - x0):+.3g} ({(x1 - x0) / x0 * 100:+.1f} %)" if x0 else f"{x1 - x0:+.3g}"))
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

with tabs[1]:
    lab = [c for c in ss.cases if c.get("kind") == "lab"]
    if not lab:
        st.info("No saved lab cases yet: use 'Save case' in the Thermodynamics Lab.")
    else:
        pick = st.multiselect("Cases", [c["name"] for c in lab], default=[c["name"] for c in lab][:4])
        sel = [c for c in lab if c["name"] in pick]
        if sel:
            import plotly.graph_objects as go
            for var, lab_, f, o in (("P", "Tank pressure [kPa]", 1e-3, 0), ("T", "Tank temperature [°C]", 1, -K0), ("cum_W_elec", "Cumulative electrical work [kJ]", 1e-3, 0)):
                fig = go.Figure()
                for c in sel:
                    fig.add_scatter(x=c["series"]["t"], y=np.asarray(c["series"][var]) * f + o, name=c["name"], mode="lines")
                fig.update_layout(title=lab_, xaxis_title="t [s]", height=320)
                st.plotly_chart(fig, config=pcfg(), width="stretch")
            st.dataframe(pd.DataFrame([dict(Case=c["name"], **{k: c["summary"].get(k) for k in ("t_cutoff", "P_final", "T2_max", "W_elec_total", "eta_II")})
                                       for c in sel]), hide_index=True, width="stretch")

with tabs[2]:
    ac = [dict(name=a["name"], build=a["build"]) for a in ss.garage if garage.is_complete(a["build"])]
    ac += [c for c in ss.cases if c.get("kind") == "aircraft"]          # builds saved by older versions of the app
    if not ac:
        st.info("No finished aircraft yet: complete one in the Hangar (My Aircraft lists them all).")
    else:
        rows = []
        for c in ac:
            p = build_params(c["build"]); ps = performance_summary(p)
            rows.append(dict(Build=c["name"], **{"mass [kg]": p["mass"], "CG [%MAC]": 100 * p["cg_mac"], "T/W": ps["TW"], "V_stall": ps["V_stall"],
                                                 "endurance [min]": ps.get("endurance_min"), "V_max": ps.get("V_max"),
                                                 "T_ESC full [°C]": ps.get("T_esc_full", np.nan) - K0}))
        st.dataframe(pd.DataFrame(rows).round(2), hide_index=True, width="stretch")

ui.next_step("Found a better combination? Build it in the Hangar and fly it.", "hangar", "Hangar")
