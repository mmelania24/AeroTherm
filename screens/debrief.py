"""FLIGHT RECORDER & DEBRIEF: plots, energy ledger, replay with Thermal Vision, JS-vs-Python check, export."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from game import garage

from components.flight_sim import flight_sim
from engine.replay import KEYS
from viz.format import badges, kpi_row, K0
from viz.math_panels import lumped_math
from viz.plots import line, config as pcfg

ss = st.session_state
st.markdown("## Flight Recorder & Debrief")
st.markdown(badges("trans", "sssf", "course") + "&nbsp; Every flight is logged in the browser and **replayed step by step "
            "in Python** (engine/flight.py); everything below comes from that authoritative replay.", unsafe_allow_html=True)

if not ss.flights:
    st.info("No flights recorded yet. Fly a mission or a free flight and end it (land, crash, or press 'End flight → Debrief').")
    st.page_link(ss["_pages"]["flight"], label="Go fly →", icon="✈")
    st.stop()

by_id = {f["id"]: f for f in ss.flights}      # look up by id: the recorder keeps only the most recent flights
ids = list(by_id)
sel = st.selectbox("Flight", ids[::-1], format_func=lambda i: f"#{i} · {by_id[i]['title']} · {by_id[i]['reason']}")
rec = by_id[sel]
if rec["id"] > ss.get("tut_last_flight_id", 0):
    ss.tut_debrief_seen = True                 # tutorial step: the player opened the debrief of a tutorial flight
rep, p, s = rec["replay"], rec["p"], rec["replay"]["state"]
d = rep["data"]
if len(d["t"]) < 2:
    st.warning("This flight is too short to analyse (less than 0.2 s recorded).")
    st.stop()

kpi_row([("Flight time", s["t"], "s", 1), ("Distance", s["dist"], "m", 0), ("Max altitude", float(np.max(d["agl"])), "m AGL", 0),
         ("Chemical energy", s["E_chem"] / 1e3, "kJ", 2), ("Thrust work", s["E_thrust"] / 1e3, "kJ", 2),
         ("Peak ESC", s["max_Te"] - K0, "°C", 1), ("Peak motor", s["max_Tm"] - K0, "°C", 1)])
if rec.get("ev"):
    ev = rec["ev"]
    st.markdown(f"**{rec['title']}: {'SUCCESS' if ev['success'] else 'not completed'} · score {ev['score']:.0f}/100.** {ev['analysis']}")

tabs = st.tabs(["Replay (3D + Thermal Vision)", "Flight data", "Thermal history", "Energy ledger (1st law)", "Events", "Validation", "Export"])

with tabs[0]:
    st.caption("Scrub the bar or press Play. Press T for Thermal Vision: component colours come from the recorded temperatures.")
    rp = {k: [float(x) for x in d[k]] for k in ("t", "x", "y", "z", "psi", "th", "phi", "V", "agl", "vs", "Tb", "Te", "Tm", "soc",
                                                 "throttle", "I", "V_t", "P_chem", "P_shaft", "T", "D", "Q_batt", "Q_esc",
                                                 "Q_mot", "qob", "qoe", "qom", "T_amb", "rho", "E_chem", "alpha")}
    flight_sim(sid=f"replay-{rec['id']}", params=p, env=rec["env"], start=rec["start"], mission=rec["mission_def"],
               launch=rec["launch"], settings=dict(invert=ss.settings.get("invert", False), quality=ss.settings.get("quality", "auto"),
                             thermal_scale=ss.settings.get("thermal_scale", "fixed"), t_min=ss.settings.get("t_min", 0),
                             t_max=ss.settings.get("t_max", 120)),
               replay=rp, geo=garage.geometry(rec["build"], rec.get("livery")), key=f"replay_{rec['id']}")

with tabs[1]:
    t = d["t"]
    c1, c2 = st.columns(2)
    c1.plotly_chart(line(t, {"Altitude AGL [m]": d["agl"]}, "Altitude", "t [s]", "m"), config=pcfg(), width="stretch")
    c2.plotly_chart(line(t, {"Airspeed": d["V"], "Vertical speed": d["vs"]}, "Speed", "t [s]", "m/s"), config=pcfg(), width="stretch")
    c1.plotly_chart(line(t, {"Chemical P": d["P_chem"], "Shaft P": d["P_shaft"], "Thrust power T·V": d["T"] * d["V"]},
                         "Power chain", "t [s]", "W"), config=pcfg(), width="stretch")
    c2.plotly_chart(line(t, {"Current": d["I"], "Terminal voltage": d["V_t"]}, "Battery electrical state", "t [s]", "A / V"),
                    config=pcfg(), width="stretch")
    fig = go.Figure(go.Scatter(x=d["x"], y=-d["z"], mode="lines", line=dict(color="#38c6f4", width=2.5), name="track"))
    fig.add_shape(type="rect", x0=-9, x1=9, y0=0, y1=300, line=dict(color="#ffb020"), fillcolor="rgba(255,176,32,.15)")
    for r in rec["mission_def"].get("rings", []):
        fig.add_trace(go.Scatter(x=[r["x"]], y=[-r["z"]], mode="markers", marker=dict(size=12, symbol="circle-open", color="#5dff9b"),
                                 showlegend=False))
    fig.update_layout(title="Ground track (north up; runway in amber)", xaxis_title="east [m]", yaxis_title="north [m]", height=420,
                      yaxis=dict(scaleanchor="x"))
    st.plotly_chart(fig, config=pcfg(), width="stretch")

with tabs[2]:
    t = d["t"]
    hl = [(p["T_lim_b"], "battery limit", "#ff6a4a"), (p["T_lim_e"], "ESC limit", "#ffb020")]
    st.plotly_chart(line(t, {"Battery": d["Tb"] - K0, "ESC": d["Te"] - K0, "Motor": d["Tm"] - K0, "Ambient": d["T_amb"] - K0},
                         "Component temperatures (lumped models)", "t [s]", "°C", hlines=hl, height=380), config=pcfg(), width="stretch")
    st.plotly_chart(line(t, {"Q_gen battery (I²R)": d["Q_batt"], "Q_out battery": d["qob"], "Q_gen ESC": d["Q_esc"],
                             "Q_out ESC": d["qoe"], "Q_gen motor": d["Q_mot"], "Q_out motor": d["qom"]},
                         "Heat generated vs. heat rejected by convection", "t [s]", "W",
                         dash={"Q_out battery": "dot", "Q_out ESC": "dot", "Q_out motor": "dot"}), config=pcfg(), width="stretch")
    st.caption("When the dotted line (rejection) is below the solid line (generation) the component is heating up: "
               "m c dT/dt = Q̇_gen − hA(T − T∞).")
    i = st.slider("Inspect time [s]", 0.0, float(t[-1]), float(t[-1]), 0.1, key="db_ti")
    k = int(np.searchsorted(t, i)) if i < t[-1] else len(t) - 1
    hA_e = d["qoe"][k] / max(d["Te"][k] - d["T_amb"][k], 1e-6)
    lumped_math("ESC", p["mc_esc"], d["Q_esc"][k], hA_e, d["Te"][k], d["T_amb"][k], key="db_esc")

with tabs[3]:
    E = s["E_chem"]
    Qb, Qe, Qm = s["Q_b"], s["Q_e"], s["Q_m"]
    W_sh, E_T, E_pl = s["W_shaft"], s["E_thrust"], s["E_prop_loss"]
    rows = [
        dict(CV="Battery", In="chemical energy " + f"{E / 1e3:.3f} kJ", Out=f"electrical {(E - Qb) / 1e3:.3f} kJ + heat {Qb / 1e3:.3f} kJ",
             Residual=f"{(E - (E - Qb) - Qb):.2e} J"),
        dict(CV="ESC", In=f"electrical {(E - Qb) / 1e3:.3f} kJ", Out=f"to motor {(E - Qb - Qe) / 1e3:.3f} kJ + heat {Qe / 1e3:.3f} kJ", Residual="0 (by construction)"),
        dict(CV="Motor", In=f"electrical {(E - Qb - Qe) / 1e3:.3f} kJ", Out=f"shaft {W_sh / 1e3:.3f} kJ + heat {Qm / 1e3:.3f} kJ",
             Residual=f"{(E - Qb - Qe - Qm - W_sh):.2e} J"),
        dict(CV="Propeller (SSSF, KE)", In=f"shaft {W_sh / 1e3:.3f} kJ", Out=f"thrust work {E_T / 1e3:.3f} kJ + slipstream KE/profile {E_pl / 1e3:.3f} kJ",
             Residual=f"{(W_sh - E_T - E_pl):.2e} J"),
    ]
    st.markdown("**Component energy balances (each is its own CV; heat generated stays as stored energy until convected away)**")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    # Sankey
    lab = ["Battery chemical", "Battery heat (I²R)", "ESC heat", "Motor heat", "Shaft work", "Thrust work", "Propeller losses (KE)"]
    fig = go.Figure(go.Sankey(node=dict(label=lab, color=["#ffb020", "#ff6a4a", "#ff6a4a", "#ff6a4a", "#38c6f4", "#5dff9b", "#c9a0ff"], pad=18),
                              link=dict(source=[0, 0, 0, 0, 4, 4], target=[1, 2, 3, 4, 5, 6],
                                        value=[max(Qb, 1e-9), max(Qe, 1e-9), max(Qm, 1e-9), max(W_sh, 1e-9), max(E_T, 1e-9), max(E_pl, 1e-9)])))
    fig.update_layout(title="Where the battery energy went (kJ scale)", height=360)
    st.plotly_chart(fig, config=pcfg(), width="stretch")
    # whole-aircraft mechanical ledger
    m = p["mass"]
    V0 = 0.0
    KE = 0.5 * m * (s["vx"] ** 2 + s["vy"] ** 2 + s["vz"] ** 2)
    st.markdown("**Whole aircraft (mechanical energy, closed system moving through air):**")
    st.latex(r"\Delta KE + \Delta PE = W_{thrust} + W_{drag} + W_{lift,side} + W_{friction} \quad(\text{work of each force on the CV})")
    dPE = -s["W_grav"]
    lhs = KE + dPE
    rhs = s["E_thrust"] + s["W_drag"] + s["W_aero_other"] + s["W_fric"]
    st.markdown(f"ΔKE = {KE / 1e3:.3f} kJ, ΔPE = {dPE / 1e3:.3f} kJ, W_thrust = {s['E_thrust'] / 1e3:.3f} kJ, "
                f"W_drag = {s['W_drag'] / 1e3:.3f} kJ, W_lift/side = {s['W_aero_other'] / 1e3:.3f} kJ, W_friction = {s['W_fric'] / 1e3:.3f} kJ.")
    if rec["launch"]:
        st.caption(f"The catapult added {0.5 * m * rec['launch']['v'] ** 2 / 1e3:.3f} kJ of kinetic energy at release "
                   "(pneumatic boundary work from the Category 6 tank); it is not included in the in-flight work terms.")
    res = lhs - rhs - (0.5 * m * rec['launch']['v'] ** 2 if rec["launch"] else 0.0)
    st.markdown(f"Residual (LHS − RHS) = **{res:.1f} J** ({abs(res) / max(abs(lhs), abs(rhs), 1.0):.2%} of the largest term). "
                "Ground contact (landing impact, kinematic constraints that remove the normal velocity) is the main source of any residual.")

with tabs[4]:
    evs = rec["log"].get("events", [])
    if evs:
        st.dataframe(pd.DataFrame(evs, columns=["t [s]", "type", "event"]), hide_index=True, width="stretch")
    pev = rep["events"]
    if pev:
        st.markdown("**Events found by the Python replay:**")
        st.dataframe(pd.DataFrame(pev, columns=["t [s]", "type", "event"]), hide_index=True, width="stretch")
    st.caption(f"Flight ended: {rec['reason']}. Rings passed (Python replay): {rep['rings_passed']}.")

with tabs[5]:
    st.markdown("**Browser (JavaScript) simulation vs. authoritative Python replay** at common 10 Hz sample times:")
    cmp_ = rec["compare"]
    if cmp_:
        st.dataframe(pd.DataFrame([dict(Quantity=k, **{"Max |difference|": v["max_abs"], "Unit": v["unit"],
                                                        "Relative to max value": v["max_abs"] / max(v["scale"], 1e-12)})
                                   for k, v in cmp_.items()]), hide_index=True, width="stretch")
        st.caption("Both implementations integrate the same equations with the same fixed step (1/120 s); differences arise only "
                   "from floating-point library differences and grow slowly with time (chaotic sensitivity of flight dynamics).")
    else:
        st.info("No browser samples to compare (flight shorter than one sample).")

with tabs[6]:
    df = pd.DataFrame({k: d[k] for k in KEYS})
    st.download_button("Download flight data (CSV, SI units)", df.to_csv(index=False).encode(), f"aerotherm_flight_{rec['id']}.csv",
                       "text/csv")
    st.dataframe(df.head(50), hide_index=True, width="stretch")
