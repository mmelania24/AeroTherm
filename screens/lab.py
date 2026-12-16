"""EXPERIMENT LAB — the Category 6 integrated system operated like equipment.

Compressor (SSSF) -> aftercooler (SSSF) -> storage tank (transient, uniform state) -> launch valve -> catapult.
* Control console: switches and dials.  Every change re-runs the authoritative Python model (cached).
* The rig animates the solver output, highlights the components the last change acts on and shows dial gauges.
* "What changed" compares the run before and after the change; explanations come from game/labexp.py and are shown
  only when the comparison supports them.
* Optional guided experiments (predict -> change one control -> see why).
* Optional Engineering Details: governing equations with substitutions, mass and energy balances, detailed graphs,
  SSSF vs transient, assumptions and solver information, and every rig setting.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.lab_anim import lab_animation
from engine.aircraft import build_params
from engine.constants import CP_AIR, CV_AIR, K_AIR, R_AIR
from engine.launcher import LaunchConfig, simulate_launch
from engine.tank_system import FILL_ATOL, FILL_MAX_EVALS, FILL_MAX_SEGMENTS, T_FLOOR, FillConfig, simulate_fill
from engine.solver_guard import SolverWorkLimit
from game import labexp as LX
from game.missions import LAB_MISSION, evaluate_lab_mission
from viz import ui
from viz.format import K0, badges, kpi_row, card
from viz.math_panels import compressor_math, aftercooler_math, tank_math
from viz.plots import line, config as pcfg, sankey_tint

ss = st.session_state
MAX_CASES = 50                           # saved comparison cases kept in the session (about 25 kB each)
ss.setdefault("fill_overrides", {})
ss.setdefault("lab_prev", None)          # full FillConfig dict before the last change (for "What changed")
ss.setdefault("lab_exp_done", {})        # guided experiment id -> time completed


@st.cache_data(show_spinner=False, max_entries=64)
def run_fill(cfg_json: str):
    return simulate_fill(FillConfig(**json.loads(cfg_json)))


def cfg_from_state() -> FillConfig:
    return FillConfig(**{**asdict(FillConfig()), **ss.fill_overrides})


def _cj(c: dict) -> str:
    return json.dumps(c, sort_keys=True)


# ------------------------------------------------------------------------------------------------ callbacks
def _set_cfg(full: dict, prev: dict | None) -> None:
    ss.lab_prev = prev
    ss.fill_overrides = dict(full)
    ss.lab_sync = True                    # console widgets re-read the configuration on the next run


def _on_console(key: str) -> None:
    cur = asdict(cfg_from_state())
    vals = {k: ss.get(k, v) for k, v in LX.panel_values(cur).items()}
    ch = LX.panel_overrides(key, vals, cur)
    if ch:
        ss.lab_prev = cur
        ss.fill_overrides = {**ss.fill_overrides, **ch}


def _undo() -> None:
    if ss.lab_prev:
        _set_cfg(ss.lab_prev, asdict(cfg_from_state()))


def _reset_rig() -> None:
    _set_cfg({}, asdict(cfg_from_state()))


def _exp_setup(eid: str) -> None:
    _set_cfg(LX.EXP_BY_ID[eid].base, None)
    ss.pop(f"lab_pred_{eid}", None)
    ss.lab_exp_run = eid                  # results are shown only for the experiment the player actually set up


def _exp_apply(eid: str) -> None:
    e = LX.EXP_BY_ID[eid]
    _set_cfg({**LX.exp_base(e), **e.target}, asdict(cfg_from_state()))


def _exp_next(eid: str) -> None:
    ids = [e.id for e in LX.EXPERIMENTS]
    ss.lab_exp_pick = LX.EXP_BY_ID[ids[(ids.index(eid) + 1) % len(ids)]].title


# ------------------------------------------------------------------------------------------------ state
cfg = cfg_from_state()
C = asdict(cfg)
if ss.pop("lab_sync", False) or any(k not in ss for k in LX.PANEL):
    for k, v in LX.panel_values(C).items():
        ss[k] = v

ui.page_header("Experiment Lab",
               "Charge the catapult's air tank. The compressor squeezes air, the aftercooler cools it and the tank "
               "stores it. Change one setting at a time and watch what happens.",
               eng_note="Compressor and aftercooler are steady-state steady-flow (SSSF) devices; the storage tank is a "
                        "transient uniform-state control volume. The charged tank powers the aircraft catapult.")
if ui.eng():
    st.markdown(badges("sssf", "trans", "course"), unsafe_allow_html=True)

t1, t2, t3, t4 = st.columns([1.25, 1.25, 1, 1])
guided = t1.toggle("Guided experiment mode", key="lab_guided",
                   help="Step-by-step experiments: set up the rig, predict, change one control, then see why.")
details = t2.toggle("Engineering Details", value=ui.eng(), key=f"lab_details_{ui.mode()}",
                    help="Governing equations, assumptions, numerical substitutions, mass and energy balances, "
                         "detailed graphs and solver information.")
t3.button("Undo last change", on_click=_undo, disabled=not ss.lab_prev, width="stretch", key="lab_undo")
t4.button("Reset rig", on_click=_reset_rig, width="stretch", key="lab_reset",
          help="Back to the standard rig settings.")

# ------------------------------------------------------------------------------------------------ run the model
try:
    res = run_fill(_cj(C))
except ValueError as e:
    st.error(f"Invalid operating conditions: {e}")
    st.button("Undo last change", on_click=_undo, disabled=not ss.lab_prev, key="lab_undo_err")
    st.stop()
except SolverWorkLimit as e:
    st.error(str(e))
    st.button("Undo last change", on_click=_undo, disabled=not ss.lab_prev, key="lab_undo_err")
    st.stop()
cfg_json = _cj(C)
sid = hashlib.md5(cfg_json.encode()).hexdigest()[:10]
s = res.summary
d = res.data


def _prev_run(prev: dict | None):
    if not prev:
        return None
    try:
        return run_fill(_cj(prev))
    except (ValueError, SolverWorkLimit):
        return None


KIND = {"what": ("changed", "What changed"), "why": ("why", "Why"), "note": ("tip", "Fair test?"), "warn": ("warn", "Limit")}


def show_explanation(ex: dict, expanded_rows: bool) -> None:
    for kind in ("what", "why", "note", "warn"):
        lines = [t for k, t in ex["lines"] if k == kind]
        if lines:
            k, title = KIND[kind]
            body = lines[0] if len(lines) == 1 else "<ul style='margin:4px 0 0 18px;padding:0'>" + "".join(
                f"<li>{t}</li>" for t in lines) + "</ul>"
            ui.callout(k, title, body)
    with st.expander("Before and after: the numbers", expanded=expanded_rows):
        st.dataframe(pd.DataFrame(ex["rows"]), hide_index=True, width="stretch")


# ------------------------------------------------------------------------------------------------ guided experiment
hl, changed_lbl = [], ""
if guided:
    with st.container(border=True, key="lab_exp_box"):
        titles = [e.title for e in LX.EXPERIMENTS]
        if ss.get("lab_exp_pick") not in titles:
            ss.lab_exp_pick = titles[0]
        ec1, ec2 = st.columns([2.2, 1])
        e = LX.EXPERIMENTS[titles.index(ec1.selectbox("Experiment", titles, key="lab_exp_pick"))]
        eid = e.id
        started = ss.get("lab_exp_run") == eid
        status = LX.exp_status(e, C) if started else "setup"
        if status == "done" and eid not in ss.lab_exp_done:
            ss.lab_exp_done[eid] = time.time()
        ec2.markdown(f'<div class="at-exp-done">Completed {len(ss.lab_exp_done)} of {len(titles)}<br>' + "".join(
            f'<span title="{x.title}" class="{"on" if x.id in ss.lab_exp_done else ""}">●</span>' for x in LX.EXPERIMENTS)
            + "</div>", unsafe_allow_html=True)
        st.markdown(f"**{e.title}** {e.question}")
        step = {"setup": 1, "other": 1, "ready": 2, "wrong_dir": 3, "done": 4}[status]
        st.markdown('<div class="at-steps">' + "".join(
            f'<div class="at-step {"cur" if i + 1 == step else ("done" if i + 1 < step else "")}"><span>{i + 1}</span>{n}</div>'
            for i, n in enumerate(["Set up the rig", "Predict", "Change one control", "See why"])) + "</div>",
            unsafe_allow_html=True)
        if status in ("setup", "other"):
            if status == "other":
                moved = ", ".join(LX.GROUPS.get(g, (g,))[0] for g in LX.changed_groups(LX.exp_base(e), C))
                ui.callout("warn", "The rig no longer matches this experiment",
                           f"Something other than the experiment's control has changed (<b>{moved}</b>). Set up the "
                           "rig again to start over.")
            else:
                ui.callout("what", "Step 1: set up the rig", "This loads the experiment's starting settings on the "
                           "console. Your current settings are replaced; <b>Undo last change</b> brings them back.")
            st.button("Set up the rig", on_click=_exp_setup, args=(eid,), type="primary", key="lab_exp_setup")
        elif status in ("ready", "wrong_dir"):
            pred = st.radio(e.predict, list(e.options), index=None, key=f"lab_pred_{eid}", horizontal=True)
            if status == "wrong_dir":
                ui.callout("warn", "That moved the control the other way", e.instruct + " Or set up the rig again.")
                st.button("Set up the rig again", on_click=_exp_setup, args=(eid,), key="lab_exp_setup2")
            elif pred is None:
                ui.callout("tip", "Step 2: predict first", "Choose what you think will happen. There is no penalty for "
                           "being wrong: the point is to compare your idea with the physics.")
            else:
                ui.callout("next", "Step 3: change one control", e.instruct + " Use the control console below and watch "
                           "the gauges, or let the lab do it.")
                st.button("Make the change for me", on_click=_exp_apply, args=(eid,), key="lab_exp_apply")
        else:  # done: the experiment control moved the right way and nothing else changed
            r_base = run_fill(_cj(LX.exp_base(e)))
            ma, mb = LX.metrics(r_base), LX.metrics(res)
            ans = LX.exp_answer(e, ma, mb)
            pred = ss.get(f"lab_pred_{eid}")
            pred = e.options.index(pred) if pred in e.options else None
            if pred is None:
                ui.callout("what", "Result", f"The simulation shows: <b>{e.options[ans]}</b>. (You changed the control "
                           "before predicting; set up the rig again to try with a prediction.)")
            elif pred == ans:
                ui.callout("next", "Your prediction was right", f"You predicted <b>{e.options[pred]}</b> and the "
                           f"simulation agrees: <b>{e.options[ans]}</b>.")
            else:
                ui.callout("warn", "Not quite", f"You predicted <b>{e.options[pred]}</b>; the simulation shows "
                           f"<b>{e.options[ans]}</b>. The explanation below shows why.")
            ex = LX.explain(r_base, res)
            show_explanation(ex, ui.eng())
            hl, changed_lbl = ex["hl"], ", ".join(LX.GROUPS.get(g, (g,))[0] for g in ex["groups"])
            st.caption(f"Experiments completed: {len(ss.lab_exp_done)} of {len(LX.EXPERIMENTS)}.")
            st.button("Next experiment", on_click=_exp_next, args=(eid,), key="lab_exp_next")

# ------------------------------------------------------------------------------------------------ control console
LBL = 2 if ui.eng() else 1
HELP = {
    "lab_p_eta": "How much of the compressor's work goes into pressure rather than extra heating. 1.0 is ideal.",
    "lab_p_mdot": "How much air the compressor pushes into the tank each second. Faster fills need more power.",
    "lab_p_eps": "How much of the possible cooling the aftercooler achieves. 0 = no cooling, 1 = cools fully to the "
                 "surrounding air temperature.",
    "lab_p_hA": "How easily heat escapes through the tank wall. 0 = perfectly insulated; larger = finned/better cooled.",
    "lab_p_sw": "Stops the compressor when the tank reaches the stop pressure. Without it the compressor runs until "
                "its timer ends.",
    "lab_p_pc": "The pressure at which the pressure switch stops the compressor.",
    "lab_p_day": "Sets the air drawn into the compressor, the surrounding air and the tank's starting temperature together.",
    "lab_p_vent": "Opens the valve that feeds the catapult (here it vents to the atmosphere) partway through the run.",
}


def _ctl(key: str, disabled: bool = False) -> None:
    grp, lb, le, rng = LX.PANEL[key]
    label = (lb, le)[LBL - 1]
    if rng is None:
        st.toggle(label, key=key, on_change=_on_console, args=(key,), help=HELP[key], disabled=disabled)
    else:
        lo, hi, step = rng
        st.slider(label, lo, hi, step=step, key=key, on_change=_on_console, args=(key,), help=HELP[key], disabled=disabled,
                  format=LX.FMT[key])


with st.container(border=True, key="lab_console"):
    st.markdown('<div class="at-console-t">CONTROL CONSOLE <span>each change re-runs the model</span></div>',
                unsafe_allow_html=True)
    k1, k2, k3, k4 = st.columns(4)
    with k1:
        st.markdown("**Compressor**")
        _ctl("lab_p_eta")
        _ctl("lab_p_mdot")
    with k2:
        st.markdown("**Aftercooler & tank**")
        _ctl("lab_p_eps")
        _ctl("lab_p_hA")
    with k3:
        st.markdown("**Pressure switch**")
        _ctl("lab_p_sw")
        _ctl("lab_p_pc", disabled=not ss.get("lab_p_sw", True))
    with k4:
        st.markdown("**Conditions & valve**")
        _ctl("lab_p_day")
        _ctl("lab_p_vent")
        if cfg.t_vent_open is not None and cfg.CdA_vent > 0:
            st.caption(f"Valve opens at t = {cfg.t_vent_open:.0f} s, C_dA = {cfg.CdA_vent * 1e6:.1f} mm² "
                       "(change in Engineering Details → All rig settings).")

# ------------------------------------------------------------------------------------------------ what changed
if not guided:
    prev_res = _prev_run(ss.lab_prev)
    if prev_res is not None and LX.changed_groups(prev_res.cfg, C):
        ex = LX.explain(prev_res, res)
        hl, changed_lbl = ex["hl"], ", ".join(LX.GROUPS.get(g, (g,))[0] for g in ex["groups"])
        with st.container(border=True, key="lab_changed"):
            show_explanation(ex, ui.eng())
    elif not ss.lab_prev:
        ui.callout("tip", "Try it", "Move one dial on the console, for example the <b>Aftercooler fan</b>. The rig re-runs, "
                   "the parts your change affects light up, and this panel explains what changed and why.")

for w in res.warnings:
    st.warning(w)

# ------------------------------------------------------------------------------------------------ the rig
if "nocomp" not in st.query_params.get("dbg", ""):
    lab_animation(res, cfg, sid, dbg=st.query_params.get("dbg", ""), hl=hl, changed=changed_lbl)
st.caption("Pause, scrub or speed up the run with the bar under the rig. Thermal Vision colours each device by its "
           "computed temperature; arrow widths scale with the computed power and heat flows. The animation replays "
           "the solver's results; nothing is invented in the browser.")
if res.events:
    st.markdown(" · ".join(f"**t = {t_ev:.1f} s** {msg}" for t_ev, msg in res.events))

if ui.eng():
    kpi_row([("Final tank pressure", s["P_final"] / 1e3, "kPa abs", 0), ("Peak tank pressure", s["P_max"] / 1e3, "kPa", 0),
             ("Final tank temperature", s["T_final"] - K0, "°C", 1),
             ("Max compressor exit T", s["T2_max"] - K0, "°C", 0, "crit" if s["T2_max"] > cfg.T2_limit else "ok"),
             ("Mass stored", (s["m_final"] - s["m0"]) * 1e3, "g", 2), ("Electrical work", s["W_elec_total"] / 1e3, "kJ", 2),
             ("Stored exergy Φ", s["Phi_final"] / 1e3, "kJ", 2), ("Energy residual", s["energy_res_rel"] * 100, "%", 5, "ok")])
else:
    M_ = LX.metrics(res)
    kpi_row([("Tank pressure at the end", s["P_final"] / 1e3, "kPa", 0), ("Air stored", M_["m_stored"] * 1e3, "g", 1),
             ("Compressor ran for", M_["t_run"], "s", 1),
             ("Hottest air from the compressor", M_["T2_max"] - K0, "°C", 0, "crit" if M_["over_T2"] else "ok"),
             ("Electrical energy used", s["W_elec_total"] / 1e3, "kJ", 2)])

# ------------------------------------------------------------------------------------------------ use the tank
st.markdown("### Use the charged tank")
tabs = st.tabs(["Fire the catapult", "Mission 2: Under Pressure", "Save / export"])

with tabs[0]:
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

with tabs[1]:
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

with tabs[2]:
    nm = st.text_input("Case name", value=f"η={cfg.eta_s:.2f}, ε={cfg.eps_ac:.2f}, hA={cfg.hA:.1f}")
    if st.button("Save this run as a comparison case"):
        idx = np.unique(np.linspace(0, len(res.t) - 1, 300).astype(int))
        ss.cases.append(dict(name=nm, kind="lab", cfg=asdict(cfg), summary={k: (float(v) if v is not None else None) for k, v in s.items()},
                             series={k: [float(x) for x in np.asarray(d[k])[idx]] for k in ("t", "P", "T", "m", "U", "Phi", "W_elec", "cum_W_elec", "T2")}))
        if len(ss.cases) > MAX_CASES:                 # bounded session memory: keep the most recent cases
            del ss.cases[: len(ss.cases) - MAX_CASES]
            st.caption(f"Only the {MAX_CASES} most recent saved cases are kept.")
        st.success(f"Saved '{nm}'. Open Compare / What-If to overlay cases.")
    df = pd.DataFrame({k: d[k] for k in ("t", "P", "T", "m", "m_in", "m_out", "T2", "T3", "W_comp", "W_elec", "Q_ac", "Q_wall", "U", "H", "Phi",
                                         "cum_W_elec", "cum_Q_ac", "cum_Q_wall", "mass_res", "energy_res")})
    st.download_button("Download time series (CSV, SI units)", df.to_csv(index=False), "aerotherm_lab_run.csv", "text/csv")
    st.download_button("Download configuration (JSON)", cfg_json, "aerotherm_lab_config.json", "application/json")

# ------------------------------------------------------------------------------------------------ engineering details
if details:
    st.markdown("### Engineering Details")
    st.caption("Everything below is computed from the run above: governing equations with the numbers substituted, "
               "balances, graphs, the assumptions behind each control volume and how the equations were solved.")
    et = st.tabs(["Equations & substitutions", "Mass & energy balance", "Detailed graphs", "SSSF vs transient",
                  "Assumptions & solver", "All rig settings"])

    with et[0]:
        st.markdown("Pick a moment in the run. Each device's governing equation is shown with that moment's numbers.")
        i_sel = st.slider("Time at which to evaluate the equations [s]", 0.0, float(d["t"][-1]), float(min(10.0, d["t"][-1])), 0.5)
        i = int(np.searchsorted(d["t"], i_sel))
        i = min(i, len(d["t"]) - 1)
        Pm = d["P"][i] + cfg.dP_line
        compressor_math(cfg.P_in, cfg.T_in, Pm, d["m_in"][i] if d["comp_on"][i] else cfg.m_dot_rated, cfg.eta_s, key="lab_cm")
        aftercooler_math(d["T2"][i], cfg.T_amb, d["m_in"][i] if d["comp_on"][i] else cfg.m_dot_rated, cfg.eps_ac, key="lab_am")
        tank_math(res, i, cfg, key="lab_tm")

    with et[1]:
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
        sankey_tint(sank).update_layout(title="Energy flow (J) — compressor work becomes enthalpy, part is rejected, part is stored", height=380)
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

    with et[2]:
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

    with et[3]:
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

    with et[4]:
        st.markdown("#### Assumptions, by control volume")
        ASSUME = [
            ("Compressor: SSSF control volume",
             ["Steady state, steady flow at every instant (quasi-steady: its residence time is far shorter than the fill "
              "time; see SSSF vs transient).",
              "Adiabatic; ΔKE ≈ ΔPE ≈ 0; ideal gas with constant specific heats.",
              f"Positive-displacement flow ṁ = ṁ_rated·η_v with η_v = 1 + c − c·r^(1/n); here c = {cfg.clearance:.3f}.",
              f"Discharge pressure P₂ = P_tank + ΔP_line; here ΔP_line = {cfg.dP_line / 1e3:.1f} kPa.",
              "Exit temperature from the isentropic efficiency: T₂ = T₁ + (T₂s − T₁)/η_s (beyond AME 310).",
              "Drive motor: Ẇ_elec = |Ẇ_c| / η_motor."]),
            ("Aftercooler: SSSF heat exchanger",
             ["No work; negligible pressure drop; ΔKE ≈ ΔPE ≈ 0.",
              "Effectiveness model T₃ = T₂ − ε(T₂ − T_amb), with the surrounding air as the coolant."]),
            ("Storage tank: transient, uniform-state control volume",
             ["Rigid walls, so no boundary work (W = 0).",
              "Uniform state inside; air enters at T₃ and any vented air leaves at the tank state.",
              "Wall heat transfer Q̇ = −hA(T − T_amb) + Q̇_ext.",
              f"Valid between {T_FLOOR:.0f} K (run stops) and about 1000 K (warning: constant specific heats no longer accurate)."]),
            ("Launch / vent valve: nozzle (orifice) control volume",
             ["Adiabatic, no work, kinetic energy kept; isentropic to the throat with an effective area C_dA.",
              "Choked when P_amb/P ≤ 0.528; the flow law is regularised only within 0.1 % of equal pressures."]),
        ]
        for title, items in ASSUME:
            st.markdown(f"**{title}**\n" + "\n".join(f"- {x}" for x in items))
        st.markdown(f"**Air properties (Table A.5):** R = {R_AIR:.0f} J/kg·K, c_p = {CP_AIR:.0f} J/kg·K, "
                    f"c_v = {CV_AIR:.0f} J/kg·K, k = {K_AIR:.3f}. Sign convention: Q > 0 into the system, W > 0 out of it.")
        st.markdown("#### How the equations were solved")
        n_seg = len(res.events) + 1
        solver = pd.DataFrame([
            ("State variables", "tank mass m and temperature T (P = mRT/V follows)"),
            ("Integrator", f"scipy solve_ivp, method {cfg.method} (explicit Runge–Kutta 8(5,3))" if cfg.method == "DOP853"
             else f"scipy solve_ivp, method {cfg.method}"),
            ("Relative tolerance", f"{cfg.rtol:.0e}"),
            ("Absolute tolerances", f"{FILL_ATOL[0]:.0e} kg (mass), {FILL_ATOL[1]:.0e} K (temperature)"),
            ("Maximum step", f"{max(cfg.t_end / cfg.n_out, 1e-3):.3f} s"),
            ("Events located by the solver", "pressure-switch cut-off (stops the compressor), vent opening time, "
             f"tank emptied to ambient, temperature floor {T_FLOOR:.0f} K"),
            ("Segments in this run", f"{n_seg} (the solver restarts at each state change)"),
            ("Output samples", f"{len(res.t)}"),
            ("Work limits (stop runaway cases)", f"{FILL_MAX_EVALS:,} right-hand-side evaluations, {FILL_MAX_SEGMENTS} segments"),
            ("Balances", "work, heat and enthalpy flows integrated by the trapezoid rule from the saved rates, "
             "independently of the ODE states"),
            ("Mass residual (relative)", f"{s['mass_res_rel']:.2e}"),
            ("Energy residual (relative)", f"{s['energy_res_rel']:.2e}"),
        ], columns=["Item", "This run"])
        st.dataframe(solver, hide_index=True, width="stretch")
        if res.events:
            st.markdown("**Events in this run:** " + "; ".join(f"t = {t_ev:.2f} s: {msg}" for t_ev, msg in res.events))
        st.caption("Independent checks (analytical solutions, a fixed-step RK4 solver against DOP853, step-halving "
                   "order, limiting cases) are on the Validation page in the Engineering Center.")

    with et[5]:
        st.caption("Every rig setting, including the ones the console does not show. Applying them re-runs the model.")
        base = cfg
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
                tv = st.number_input("Vent opens at t [s]", 0.0, 7200.0, base.t_vent_open if base.t_vent_open is not None else 150.0, 5.0)
            run = st.form_submit_button("Apply all settings and run", width="stretch")

        if run:
            new_over = dict(P_in=P_in * 1e3, T_in=T_in + K0, T_amb=T_amb + K0, m_dot_rated=m_dot / 1e3, eta_s=eta,
                            clearance=clear, dP_line=dPl * 1e3, eta_motor=eta_m, eps_ac=eps, V_tank=V / 1e3, P0_tank=P0 * 1e3,
                            T0_tank=T0 + K0, hA=hA, Q_ext=Qx, P_cutoff=Pc * 1e3 if use_cut else None, t_fill_max=tf, t_end=te,
                            CdA_vent=CdA / 1e6 if vent_on else 0.0, t_vent_open=tv if vent_on else None)
            if LX.changed_groups(C, {**C, **new_over}):
                _set_cfg({**C, **new_over}, C)
                st.rerun()
            else:
                st.info("No setting changed.")

st.markdown("")
ui.next_step("Tank charged? Fire the catapult under <b>Use the charged tank</b> and save the launch, then take your "
             "aircraft flying with a catapult start.", "flight", "Fly")
