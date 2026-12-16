"""WIND TUNNEL & DESIGN TESTING: drag polar, power required vs available, propeller test stand (quasi-steady)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from engine.aircraft import build_params, level_flight
from engine.atmosphere import isa
from engine.electric import drivetrain
from engine.propeller import prop_state
from viz import ui
from viz.format import badges, K0
from viz.plots import line, config as pcfg

ss = st.session_state
ui.page_header("Wind Tunnel", "Test your aircraft on the ground: how much power it needs at each speed, and how much "
               "thrust its propeller makes.")
if ui.eng():
    st.markdown(badges("sssf", "ext") + "&nbsp; Quasi-steady tests of the current hangar build: level-flight sweep (L = W, "
                "T = D) and a static propeller test stand. Aerodynamics are beyond AME 310; the power chain and propeller "
                "CV are first-law balances.", unsafe_allow_html=True)
ui.require_complete_build("the wind tunnel")
try:
    p = build_params(ss.build)
except Exception as e:
    st.error(str(e)); st.stop()
c1, c2, c3 = st.columns(3)
h = c1.slider("Altitude [m]", 0, 3000, 0, 100)
dT = c2.slider("ISA ΔT [K]", -30, 35, 0, 1)
gear_up = c3.toggle("Gear retracted", False, disabled=not p["retract"])
T_amb, P_amb, rho = isa(h, dT)
st.caption(f"Test-section air: T = {T_amb - K0:.1f} °C, P = {P_amb / 1e3:.1f} kPa, ρ = {rho:.3f} kg/m³ (ISA troposphere).")
Vs = (2 * p["mass"] * 9.80665 / (rho * p["S"] * p["CLmax"])) ** 0.5
V = np.linspace(1.02 * Vs, 40, 120)
rows = [level_flight(p, float(v), h, dT, 0.8, gear_up) for v in V]
df = pd.DataFrame([{k: r[k] for k in ("V", "CL", "D", "L_over_D", "P_thrust", "P_shaft_req", "P_chem", "I", "feasible")} for r in rows])
df["P_para"] = [0.5 * rho * v ** 3 * p["S"] * r["CD0"] for v, r in zip(V, rows)]
df["P_ind"] = [r["D"] * v - pp for v, r, pp in zip(V, rows, df["P_para"])]
# power available: full shaft power through the propeller at each speed
df["P_avail_thrust"] = [prop_state(p["P_shaft_max"], p["eta_prof"], float(v), rho, p["D_prop"])["T"] * v for v in V]
a, b = st.columns(2)
a.plotly_chart(line(df.V, {"Thrust power required D·V": df.P_thrust, "Parasite ½ρV³SC_D0": df.P_para, "Induced": df.P_ind,
                           "Thrust power available (full throttle)": df.P_avail_thrust},
                    "Power required vs available", "V [m/s]", "W", vlines=[(Vs, "stall", "#ff6a4a")]), config=pcfg(), width="stretch")
b.plotly_chart(line(df.V, {"L/D": df.L_over_D}, "Aerodynamic efficiency", "V [m/s]", "L/D", vlines=[(Vs, "stall", "#ff6a4a")]),
               config=pcfg(), width="stretch")
a.plotly_chart(line(df.V, {"Chemical power from battery": df.P_chem, "Shaft power": df.P_shaft_req}, "Battery-to-shaft chain in level flight",
                    "V [m/s]", "W"), config=pcfg(), width="stretch")
b.plotly_chart(line(df.V, {"C_L required": df.CL}, "Lift coefficient needed (L = W)", "V [m/s]", "C_L",
                    hlines=[(p["CLmax"], "C_L,max", "#ff6a4a")]), config=pcfg(), width="stretch")
i_best = int(df.P_chem.idxmin()); j_best = int((df.P_chem / df.V).idxmin())
st.markdown(f"**Best endurance** (minimum power) at **{df.V[i_best]:.1f} m/s** ({df.P_chem[i_best]:.0f} W from the battery); "
            f"**best range** (minimum energy per metre) at **{df.V[j_best]:.1f} m/s** ({df.P_chem[j_best] / df.V[j_best]:.2f} J/m); "
            f"maximum L/D = {df.L_over_D.max():.1f}.")
st.markdown("### Static propeller test stand")
thr = np.linspace(0.05, 1, 20)
ts = []
for t_ in thr:
    d = drivetrain(t_ * p["P_shaft_max"], 0.9, p)
    ps = prop_state(d["P_shaft"], p["eta_prof"], 0.0, rho, p["D_prop"])
    ts.append(dict(throttle=t_, T=ps["T"], P_shaft=d["P_shaft"], I=d["I"], v_slip=2 * ps["v_i"], TperW=ps["T"] / max(d["P_chem"], 1e-9)))
ts = pd.DataFrame(ts)
a, b = st.columns(2)
a.plotly_chart(line(ts.throttle * 100, {"Static thrust": ts["T"]}, "Static thrust", "throttle [%]", "N",
                    hlines=[(p["mass"] * 9.80665, "weight", "#ffb020")]), config=pcfg(), width="stretch")
b.plotly_chart(line(ts.throttle * 100, {"Thrust per chemical watt": ts.TperW}, "Static efficiency (falls with power: KE loss ∝ V_e²)",
                    "throttle [%]", "N/W"), config=pcfg(), width="stretch")
st.download_button("Download sweep (CSV)", df.to_csv(index=False).encode(), "aerotherm_tunnel.csv", "text/csv")

ui.next_step("Seen how much power it needs? Take it flying and watch the same numbers live.", "flight", "Fly")
