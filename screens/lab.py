"""THERMODYNAMICS LABORATORY — Category 6 integrated system: compressor + aftercooler + transient tank + catapult."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, replace

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.lab_anim import lab_animation
from engine.aircraft import build_params
from engine.launcher import LaunchConfig, simulate_launch
from engine.tank_system import FillConfig, simulate_fill, time_to_pressure
from engine.solver_guard import SolverWorkLimit
from game.missions import LAB_MISSION, evaluate_lab_mission
from viz import ui
from viz.format import K0, badges, kpi_row, card, num
from viz.math_panels import compressor_math, aftercooler_math, tank_math
from viz.plots import line, config as pcfg

ss = st.session_state


@st.cache_data(show_spinner=False, max_entries=64)
def run_fill(cfg_json: str):
    return simulate_fill(FillConfig(**json.loads(cfg_json)))


def cfg_from_state() -> FillConfig:
    return FillConfig(**{**asdict(FillConfig()), **ss.fill_overrides})


st.markdown("## Thermodynamics Laboratory — Pneumatic Launch Rig")
st.markdown(badges("sssf", "trans", "course") + "&nbsp; Compressor and aftercooler are **steady-state steady-flow devices**; the storage "
            "tank is a **transient (uniform-state) control volume**. The charged tank powers the aircraft catapult.",
            unsafe_allow_html=True)

base = cfg_from_state()
with st.form("lab_controls"):
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown("**Inlet & surroundings**")
        P_in = st.number_input("Inlet pressure P₁ [kPa abs]", 60.0, 200.0, base.P_in / 1e3, 1.0)
        T_in = st.number_input("Inlet temperature T₁ [°C]", -30.0, 60.0, base.T_in - K0, 1.0)
        T_amb = st.number_input("Ambient temperature [°C]", -30.0, 60.0, base.T_amb - K0, 1.0)
    with c2:
        st.markdown("**Compressor (SSSF)**")
        m_dot = st.slider("Mass flow rate ṁ [g/s]", 0.1, 3.0, base.m_dot_rated * 1e3, 0.05)
        eta = st.slider("Isentropic efficiency η_s", 0.40, 1.00, base.eta_s, 0.01)
        clear = st.slider("Clearance fraction c (0 = ideal PD)", 0.0, 0.10, base.clearance, 0.005)
        dPl = st.number_input("Line pressure drop ΔP [kPa]", 0.0, 100.0, base.dP_line / 1e3, 1.0)
        eta_m = st.slider("Drive-motor efficiency", 0.5, 1.0, base.eta_motor, 0.01)
    with c3:
        st.markdown("**Aftercooler (SSSF) & tank (transient)**")
        eps = st.slider("Aftercooler effectiveness ε", 0.0, 1.0, base.eps_ac, 0.05)
        V = st.number_input("Tank volume V [L]", 0.5, 50.0, base.V_tank * 1e3, 0.5)
        P0 = st.number_input("Initial tank pressure [kPa abs]", 1.0, 1500.0, base.P0_tank / 1e3, 5.0)
        T0 = st.number_input("Initial tank temperature [°C]", -30.0, 150.0, base.T0_tank - K0, 1.0)
        hA = st.slider("Wall heat-transfer hA [W/K] (0 = insulated)", 0.0, 20.0, base.hA, 0.1)
        Qx = st.slider("External heater (+) / cooler (−) Q̇_ext [W]", -200.0, 200.0, base.Q_ext, 5.0)
    with c4:
        st.markdown("**Operation**")
        use_cut = st.checkbox("Pressure switch (stop at cut-off)", value=base.P_cutoff is not None)
        Pc = st.number_input("Cut-off pressure [kPa abs]", 150.0, 1500.0, (base.P_cutoff or 800e3) / 1e3, 10.0)
        tf = st.number_input("Max compressor run time [s]", 0.0, 3600.0, base.t_fill_max, 5.0)
        te = st.number_input("Total simulated time [s]", 1.0, 7200.0, base.t_end, 10.0)
        vent_on = st.checkbox("Open vent/launch valve during run", value=base.t_vent_open is not None)
        CdA = st.number_input("Vent effective area C_dA [mm²]", 0.0, 50.0, base.CdA_vent * 1e6, 0.5)
        tv = st.number_input("Vent opens at t [s]", 0.0, 7200.0, base.t_vent_open or 150.0, 5.0)
    run = st.form_submit_button("RUN SIMULATION", width="stretch")

if run:
    ss.fill_overrides = dict(P_in=P_in * 1e3, T_in=T_in + K0, T_amb=T_amb + K0, m_dot_rated=m_dot / 1e3, eta_s=eta,
                             clearance=clear, dP_line=dPl * 1e3, eta_motor=eta_m, eps_ac=eps, V_tank=V / 1e3, P0_tank=P0 * 1e3,
                             T0_tank=T0 + K0, hA=hA, Q_ext=Qx, P_cutoff=Pc * 1e3 if use_cut else None, t_fill_max=tf, t_end=te,
                             CdA_vent=CdA / 1e6 if vent_on else 0.0, t_vent_open=tv if vent_on else None)
cfg = cfg_from_state()
cfg_json = json.dumps(asdict(cfg), sort_keys=True)
try:
    res = run_fill(cfg_json)
except ValueError as e:
    st.error(f"Invalid operating conditions: {e}")
    st.stop()
except SolverWorkLimit as e:
    st.error(str(e))
    st.stop()
sid = hashlib.md5(cfg_json.encode()).hexdigest()[:10]
for w in res.warnings:
    st.warning(w)
s = res.summary
d = res.data

kpi_row([("Final tank pressure", s["P_final"] / 1e3, "kPa abs", 0), ("Peak tank pressure", s["P_max"] / 1e3, "kPa", 0),
         ("Final tank temperature", s["T_final"] - K0, "°C", 1),
         ("Max compressor exit T", s["T2_max"] - K0, "°C", 0, "crit" if s["T2_max"] > cfg.T2_limit else "ok"),
         ("Mass stored", (s["m_final"] - s["m0"]) * 1e3, "g", 2), ("Electrical work", s["W_elec_total"] / 1e3, "kJ", 2),
         ("Stored exergy Φ", s["Phi_final"] / 1e3, "kJ", 2), ("Energy residual", s["energy_res_rel"] * 100, "%", 5, "ok")])

tabs = st.tabs(["Integrated system (animated)", "Graphs", "Energy & mass balance", "Steady-flow vs transient",
                "Show me the math", "Mission 2 — Under Pressure", "Catapult launch → aircraft", "Save / export"])

with tabs[0]:
    if "nocomp" not in st.query_params.get("dbg", ""):
        lab_animation(res, cfg, sid, dbg=st.query_params.get("dbg", ""))
    st.caption("Click the compressor, aftercooler or tank to inspect its balance at the current time. Arrow widths scale with the "
               "computed power / heat rates; particle speed scales with ṁ. Thermal Vision colours each device by its computed "
               "(uniform) temperature. Animation interpolates solver output — no values are invented in the browser.")
    for t_ev, msg in res.events:
        st.markdown(f"- **t = {t_ev:.1f} s** — {msg}")

with tabs[1]:
    t = d["t"]
    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(line(t, {"Tank P": d["P"] / 1e3}, "Tank pressure vs time", "Time t [s]", "Pressure [kPa abs]",
                             hlines=[(cfg.P_cutoff / 1e3, "cut-off", "#ffb020")] if cfg.P_cutoff else None), config=pcfg(), width="stretch")
        st.plotly_chart(line(t, {"Tank mass": d["m"] * 1e3}, "Mass in tank vs time", "Time t [s]", "Mass m [g]"), config=pcfg(), width="stretch")
        st.plotly_chart(line(t, {"Internal energy U": (d["U"] - d["U"][0]) / 1e3, "Enthalpy H = mC_pT": (d["H"] - d["H"][0]) / 1e3,
                                 "Non-flow exergy Φ": d["Phi"] / 1e3}, "Stored energy vs time (relative to t = 0 for U, H)",
                             "Time t [s]", "Energy [kJ]"), config=pcfg(), width="stretch")
    with g2:
        Tn = np.where(d["comp_on"], d["T2"], np.nan)
        T3n = np.where(d["comp_on"], d["T3"], np.nan)
        st.plotly_chart(line(t, {"Tank T": d["T"] - K0, "Compressor exit T₂": Tn - K0, "Aftercooler exit T₃": T3n - K0},
                             "Temperatures vs time", "Time t [s]", "Temperature [°C]", hlines=[(cfg.T2_limit - K0, "T₂ limit", "#ff4d4d")]),
                        config=pcfg(), width="stretch")
        st.plotly_chart(line(t, {"Compressor power |Ẇ_c|": -d["W_comp"], "Electrical input": d["W_elec"], "Aftercooler |Q̇|": -d["Q_ac"],
                                 "Wall heat Q̇_wall": d["Q_wall"]}, "Work and heat transfer rates", "Time t [s]", "Rate [W]"),
                        config=pcfg(), width="stretch")
        st.plotly_chart(line(d["r"][d["comp_on"]], {"T₂": d["T2"][d["comp_on"]] - K0}, "Compressor exit temperature vs pressure ratio",
                             "Pressure ratio r = P₂/P₁", "T₂ [°C]"), config=pcfg(), width="stretch")
    st.plotly_chart(line(t, {"Cumulative electrical work": d["cum_W_elec"] / 1e3, "Cumulative compressor work (magnitude)": -d["cum_W_comp"] / 1e3,
                             "Heat removed by aftercooler": -d["cum_Q_ac"] / 1e3, "Heat lost through wall": -d["cum_Q_wall"] / 1e3,
                             "ΔU of tank": (d["U"] - d["U"][0]) / 1e3}, "Cumulative work, heat and stored energy", "Time t [s]", "Energy [kJ]", height=380),
                    config=pcfg(), width="stretch")
    # P-v diagram of the tank gas
    fig = go.Figure(go.Scatter(x=d["v"], y=d["P"] / 1e3, mode="lines", line=dict(width=2.5), name="tank gas"))
    fig.update_layout(title="P–v path of the gas in the tank (specific volume falls as mass enters a fixed volume)",
                      xaxis_title="Specific volume v [m³/kg]", yaxis_title="Pressure [kPa]", height=330)
    st.plotly_chart(fig, config=pcfg(), width="stretch")

with tabs[2]:
    st.markdown("#### First-law balance over the whole run (course USUF form, all terms in kJ)")
    big = pd.DataFrame([
        ("Enthalpy entering tank  Σ mᵢhᵢ", s["H_in_total"] / 1e3, "+ into tank CV"),
        ("Enthalpy leaving via vent  Σ mₑhₑ", -s["H_out_total"] / 1e3, "− out of tank CV"),
        ("Wall heat  Q_wall", s["Q_wall_total"] / 1e3, "+ in / − out"),
        ("External heater/cooler  Q_ext", s["Q_ext_total"] / 1e3, "+ in / − out"),
        ("= Change in stored internal energy  m₂u₂ − m₁u₁", s["dU"] / 1e3, "storage"),
    ], columns=["Term", "Value [kJ]", "Sign convention"])
    st.dataframe(big, hide_index=True, width="stretch")
    lhs = s["dU"]; rhs = s["H_in_total"] - s["H_out_total"] + s["Q_wall_total"] + s["Q_ext_total"]
    st.markdown(f"Residual = ΔU − (ΣH_in − ΣH_out + Q) = **{lhs - rhs:.3e} J** "
                f"(relative {s['energy_res_rel']:.2e}; from trapezoid integration of the saved flows — see Validation).")
    st.markdown("#### Device-by-device energy flow (whole run)")
    sank = go.Figure(go.Sankey(
        node=dict(label=["Electrical input", "Drive-motor loss", "Compressor shaft work", "Aftercooler heat out",
                         "Enthalpy into tank", "Wall heat loss", "Stored ΔU", "Ambient air enthalpy (in)"],
                  color=["#ffd84a", "#ff6a4a", "#5dff9b", "#ff6a4a", "#38c6f4", "#ff6a4a", "#c9a0ff", "#6ec8ff"], pad=18),
        link=dict(source=[0, 0, 2, 7, 2, 4, 4], target=[1, 2, 4, 4, 3, 5, 6],
                  value=[max(s["W_elec_total"] + s["W_comp_total"], 0), -s["W_comp_total"], max(-s["W_comp_total"] + s["Q_ac_total"], 0),
                         max(d["cum_H_atm"][-1], 0), -s["Q_ac_total"], max(-s["Q_wall_total"], 0), max(s["dU"], 0)])))
    sank.update_layout(title="Energy flow (J) — compressor work becomes enthalpy, part is rejected, part is stored", height=380)
    st.plotly_chart(sank, config=pcfg(), width="stretch")
    st.markdown("#### Conservation residuals vs time")
    st.plotly_chart(line(d["t"], {"Mass residual / mass admitted": d["mass_res"] / max(s["mass_added"], 1e-12),
                                  "Energy residual / H_in": d["energy_res"] / max(s["H_in_total"], 1e-12)},
                         "Post-processed conservation residuals (should be ~0)", "Time t [s]", "Relative residual [-]"), config=pcfg(), width="stretch")
    st.markdown("#### Second law (extension beyond AME 310)")
    st.markdown(f"- Entropy generated in compressor + aftercooler: **{s['S_gen_devices_total']:.3f} J/K**; in tank (mixing + wall): "
                f"**{s['S_gen_tank_total']:.3f} J/K** — both ≥ 0 as required.\n"
                f"- Exergy destroyed T₀S_gen = **{s['X_destroyed'] / 1e3:.2f} kJ**. Stored non-flow exergy gained ΔΦ = **{s['dPhi'] / 1e3:.2f} kJ** "
                f"of **{s['W_elec_total'] / 1e3:.2f} kJ** electrical input → second-law charging efficiency **{100 * s['eta_II']:.1f} %**.\n"
                f"- Note the distinction: the tank's internal energy U = {s['U_final'] / 1e3:.2f} kJ is **not** the work it can deliver. "
                f"Φ = (U − U₀) + P₀(V − V₀) − T₀(S − S₀) counts only what is available relative to the surroundings.")

with tabs[3]:
    st.markdown("#### How the SSSF devices and the transient tank behave differently")
    i_on = np.where(d["comp_on"])[0]
    cA, cB = st.columns(2)
    with cA:
        st.markdown(card("Compressor & aftercooler — SSSF", "At every instant ṁᵢ = ṁₑ and (dE/dt)<sub>cv</sub> = 0. Their outputs change in time "
                         "<b>only because their boundary condition (the tank pressure) changes</b>; they store nothing. Each instant is a "
                         "separate steady-state solution."), unsafe_allow_html=True)
        st.plotly_chart(line(d["t"][i_on], {"ṁ in (= ṁ out)": d["m_in"][i_on] * 1e3}, "Device mass flow: in = out (no storage)", "Time [s]", "ṁ [g/s]"),
                        config=pcfg(), width="stretch")
    with cB:
        st.markdown(card("Tank — transient", "dm/dt = ṁᵢ − ṁₑ ≠ 0 and dU/dt ≠ 0. The tank accumulates mass and energy; its state at time t "
                         "depends on the whole history (initial condition + integral of the flows)."), unsafe_allow_html=True)
        st.plotly_chart(line(d["t"], {"dm/dt = ṁ_in − ṁ_out (tank)": (d["m_in"] - d["m_out"]) * 1e3}, "Tank accumulation rate", "Time [s]", "dm/dt [g/s]"),
                        config=pcfg(), width="stretch")
    st.markdown(f"**Quasi-steady justification.** Gas residence time inside the compressor ≈ ρV_int/ṁ (≈ 5 kg/m³ × 50 cm³ / {cfg.m_dot_rated * 1e3:.1f} g/s "
                f"≈ {5 * 50e-6 / cfg.m_dot_rated:.2f} s) is far shorter than the tank fill time "
                f"({(s['t_cutoff'] or cfg.t_fill_max):.0f} s), so treating the compressor as SSSF at each instant is valid.")
    st.markdown(f"**Steady-flow comparison.** If the same {s['mass_added'] * 1e3:.2f} g had been compressed steadily at the FINAL ratio "
                f"r = {s['r_final']:.2f} the whole time, the compressor work would be {-s['W_steady_equiv'] / 1e3:.2f} kJ instead of "
                f"{-s['W_comp_total'] / 1e3:.2f} kJ. Transient filling is cheaper early on because the pressure ratio starts low.")

with tabs[4]:
    i_sel = st.slider("Time at which to evaluate the equations [s]", 0.0, float(d["t"][-1]), float(min(10.0, d["t"][-1])), 0.5)
    i = int(np.searchsorted(d["t"], i_sel))
    i = min(i, len(d["t"]) - 1)
    Pm = d["P"][i] + cfg.dP_line
    compressor_math(cfg.P_in, cfg.T_in, Pm, d["m_in"][i] if d["comp_on"][i] else cfg.m_dot_rated, cfg.eta_s, key="lab_cm")
    aftercooler_math(d["T2"][i], cfg.T_amb, d["m_in"][i] if d["comp_on"][i] else cfg.m_dot_rated, cfg.eps_ac, key="lab_am")
    tank_math(res, i, cfg, key="lab_tm")

with tabs[5]:
    M = LAB_MISSION
    st.markdown(f"### {M['title']}")
    st.markdown(M["briefing"])
    st.markdown("**Success criteria:** " + " · ".join(M["criteria_text"]))
    st.markdown("**Concepts:** " + ", ".join(M["concepts"]))
    st.caption("Set your strategy here (other lab inputs are fixed to the mission's standard rig).")
    with st.form("m2"):
        a1, a2, a3, a4 = st.columns(4)
        mm = a1.slider("ṁ [g/s]", 0.3, 2.5, 1.0, 0.05)
        ee = a2.select_slider("Compressor model", options=[0.65, 0.75, 0.85, 0.92], value=0.75,
                              format_func=lambda x: {0.65: "Budget (η 0.65)", 0.75: "Standard (η 0.75)", 0.85: "High-eff (η 0.85)", 0.92: "Premium (η 0.92)"}[x])
        ep = a3.slider("Aftercooler ε", 0.0, 0.95, 0.5, 0.05)
        pc = a4.slider("Cut-off pressure [kPa abs]", 500, 1000, 760, 10)
        go_ = st.form_submit_button("RUN MISSION ATTEMPT", width="stretch")
    if go_:
        r2, ev = evaluate_lab_mission(mm / 1e3, ee, ep, pc * 1e3)
        ss.mission_results["M2"] = max(ss.mission_results.get("M2", {"score": -1}), {"score": ev["score"], **{k: v for k, v in ev.items() if k != "rows"}},
                                       key=lambda x: x["score"])
        st.markdown(f"#### {'MISSION SUCCESS' if ev['success'] else 'MISSION FAILED'} — engineering score {ev['score']:.0f} / 100")
        st.dataframe(pd.DataFrame(ev["rows"]), hide_index=True, width="stretch")
        st.markdown("**Score formula:** " + M["score_text"])
        st.markdown("**Post-mission analysis:** " + ev["analysis"])
        st.plotly_chart(line(r2.t, {"Tank P": r2.data["P"] / 1e3}, "Your attempt: tank pressure", "Time [s]", "kPa abs",
                             hlines=[(M["P_hold_min"] / 1e3, "hold requirement", "#ffb020")], vlines=[(M["t_fill_limit"], "fill deadline", "#ff4d4d")]),
                        config=pcfg(), width="stretch")
        ss.tank_for_launch = dict(P=float(r2.data["P"][-1]), T=float(r2.data["T"][-1]), V=M["V_tank"], source="Mission 2 attempt")

with tabs[6]:
    st.markdown("#### Fire the catapult with this tank")
    st.markdown("After the valve to the compressor closes, the charged tank discharges through the launch valve (nozzle CV, choked or "
                "unchoked) into a launch cylinder. The gas in tank + cylinder is a closed adiabatic system doing boundary work on "
                "the shuttle (open piston–cylinder fed by a line). The aircraft is released at the end of the stroke.")
    if ui.require_complete_build("the catapult launch (it needs the aircraft mass)", stop=False):
        p_ac = build_params(ss.build)
        l1, l2, l3, l4 = st.columns(4)
        bore = l1.slider("Cylinder bore [mm]", 20, 60, 32, 1)
        stroke = l2.slider("Stroke / rail length [m]", 1.0, 4.0, 2.5, 0.1)
        cda = l3.slider("Launch valve C_dA [mm²]", 10, 400, 50, 5)
        theta = l4.slider("Rail angle [deg]", 0, 25, 10, 1)
        lc = LaunchConfig(V_tank=cfg.V_tank, P_tank=float(d["P"][-1]), T_tank=float(d["T"][-1]), P_amb=cfg.P_amb, T_amb=cfg.T_amb,
                          bore=bore / 1e3, stroke=stroke, CdA_valve=cda / 1e6, m_aircraft=p_ac["mass"], theta_deg=theta)
        try:
            L = simulate_launch(lc)
        except (SolverWorkLimit, ValueError) as e:
            L = None
            st.error(f"Catapult model stopped: {e}")
        if L is not None:
            (st.success if L.ok else st.error)(L.message)
        if L is not None and L.summary:
            ls = L.summary
            kpi_row([("Launch speed", ls["v_launch"], "m/s", 1), ("Stall speed (sea level)", (2 * p_ac["mass"] * 9.80665 / (1.225 * p_ac["S"] * p_ac["CLmax"])) ** 0.5, "m/s", 1),
                     ("Boundary work W_b", ls["W_b"], "J", 0), ("Aircraft KE", ls["KE_aircraft"], "J", 0),
                     ("Stored exergy Φ₁", ls["Phi_initial"], "J", 0), ("KE / Φ₁", 100 * ls["eta_launch_energy"], "%", 1),
                     ("Peak acceleration", ls["peak_accel_g"], "g", 1)])
            dl = L.data
            c1, c2 = st.columns(2)
            c1.plotly_chart(line(dl["t"] * 1000, {"Tank": dl["P_tank"] / 1e3, "Cylinder": dl["P_cyl"] / 1e3}, "Launch stroke pressures", "Time [ms]", "kPa abs"),
                            config=pcfg(), width="stretch")
            c2.plotly_chart(line(dl["t"] * 1000, {"Shuttle speed": dl["v"]}, "Shuttle speed during the stroke", "Time [ms]", "m/s"), config=pcfg(), width="stretch")
            eb = pd.DataFrame([("Initial stored exergy Φ₁", ls["Phi_initial"]), ("Boundary work W_b = ∫P_c dV", ls["W_b"]),
                               ("— pushing back the atmosphere P₀ΔV", ls["W_atm"]), ("— friction", ls["W_fric"]), ("— raising the shuttle (ΔPE)", ls["PE"]),
                               ("— kinetic energy (aircraft + shuttle)", ls["KE_total"]), ("Exergy left in the gas Φ₂", ls["Phi_final"])],
                              columns=["Energy term", "J"])
            st.dataframe(eb, hide_index=True, width="stretch")
            st.caption(f"Energy residual {ls['energy_res_rel']:.1e}, piston work-energy residual {ls['piston_res_rel']:.1e}; entropy generated {ls['S_gen']:.3f} J/K ≥ 0. "
                       "Total internal energy is not the launch energy: only part of the exergy becomes kinetic energy.")
            if st.button("Use this launch for catapult take-offs in the flight simulator", width="stretch"):
                ss.tank_for_launch = dict(P=lc.P_tank, T=lc.T_tank, V=lc.V_tank, source="Lab run", bore=bore / 1e3, stroke=stroke, CdA=cda / 1e6, theta=theta)
                st.success("Saved. Missions and free flights with a catapult start will use this tank state.")

with tabs[7]:
    nm = st.text_input("Case name", value=f"η={cfg.eta_s:.2f}, ε={cfg.eps_ac:.2f}, hA={cfg.hA:.1f}")
    if st.button("Save this run as a comparison case"):
        idx = np.unique(np.linspace(0, len(res.t) - 1, 300).astype(int))
        ss.cases.append(dict(name=nm, kind="lab", cfg=asdict(cfg), summary={k: (float(v) if v is not None else None) for k, v in s.items()},
                             series={k: [float(x) for x in np.asarray(d[k])[idx]] for k in ("t", "P", "T", "m", "U", "Phi", "W_elec", "cum_W_elec", "T2")}))
        st.success(f"Saved '{nm}'. Open Compare / What-If to overlay cases.")
    df = pd.DataFrame({k: d[k] for k in ("t", "P", "T", "m", "m_in", "m_out", "T2", "T3", "W_comp", "W_elec", "Q_ac", "Q_wall", "U", "H", "Phi",
                                         "cum_W_elec", "cum_Q_ac", "cum_Q_wall", "mass_res", "energy_res")})
    st.download_button("Download time series (CSV, SI units)", df.to_csv(index=False), "aerotherm_lab_run.csv", "text/csv")
    st.download_button("Download configuration (JSON)", cfg_json, "aerotherm_lab_config.json", "application/json")
