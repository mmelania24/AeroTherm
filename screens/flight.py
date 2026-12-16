"""FLIGHT SIMULATOR: the shared aircraft configuration flown in the 3D world (browser), replayed in Python."""
from __future__ import annotations

import hashlib
import json
import time

import streamlit as st

from components.flight_sim import flight_sim
from engine.aircraft import build_params, readiness
from engine.launcher import LaunchConfig, simulate_launch
from engine.replay import compact_log, compare, replay
from game import garage
from game.missions import FLIGHT_MISSIONS, js_mission, evaluate_flight
from viz import ui
from viz.format import badges, kpi_row

FREE_FLIGHT_MAX_S = 1800.0     # free-flight session length cap [s]
MAX_FLIGHTS_KEPT = 25          # recorder keeps the most recent flights only (bounded session memory)

ss = st.session_state

ui.page_header("Flight Simulator", "Fly the aircraft you built: throttle up, lift off near 1.3 × stall speed, fly the "
               "mission, land, then read the debrief. Press T for Thermal Vision.")
if ui.eng():
    st.markdown(badges("sssf", "trans", "ext") + "&nbsp; The propeller is an SSSF control volume, each component is a "
                "transient lumped thermal CV, and the whole aircraft keeps a first-law energy ledger. **X** shows the "
                "Engineering X-Ray control volumes.", unsafe_allow_html=True)

ui.require_complete_build("the flight simulator")
try:
    p = build_params(ss.build)
except Exception as e:  # invalid build
    st.error(f"The current hangar build cannot fly: {e}")
    st.page_link(ss["_pages"]["hangar"], label="Go to the Hangar", icon="🛠")
    st.stop()

checks = readiness(p)
failed = [c for c in checks if not c[1]]

opts = ["FREE"] + list(FLIGHT_MISSIONS.keys())
labels = {"FREE": "Free Flight (sandbox)", **{k: v["title"] for k, v in FLIGHT_MISSIONS.items()}}
c1, c2 = st.columns([2, 3])
with c1:
    mid = st.selectbox("Mission", opts, format_func=lambda k: labels[k],
                       index=opts.index(ss.get("flight_mission", "FREE")) if ss.get("flight_mission", "FREE") in opts else 0)
    ss.flight_mission = mid
with c2:
    if mid != "FREE":
        M = FLIGHT_MISSIONS[mid]
        st.markdown(f"**{M['title']}** · {M['difficulty']}  \n{M['briefing']}")
        st.caption("Objectives: " + " · ".join(M["objectives"]) + "  \nScore: " + M["score_text"])

if mid == "FREE":
    with st.expander("Free-flight environment and start", expanded=True):
        f1, f2, f3, f4, f5 = st.columns(5)
        dT = f1.slider("ISA temperature offset ΔT [K]", -30, 35, 0, 1)
        elev = f2.slider("Field elevation [m]", 0, 3000, 0, 50)
        cf = f3.slider("Cooling effectiveness [%]", 5, 100, 100, 5) / 100
        soc0 = f4.slider("Initial state of charge [%]", 5, 100, 100, 5) / 100
        start_mode = f5.radio("Start", ["runway", "catapult", "air"], horizontal=False, key="ff_start",
                              help="Catapult uses the tank you charged in the Thermodynamics Lab.")
    env = dict(dT=float(dT), elev=float(elev), cooling_factor=float(cf), soc0=float(soc0))
    start = {"runway": dict(mode="runway", x=0.0, z=-10.0, psi=0.0),
             "catapult": dict(mode="catapult", x=0.0, z=-10.0, psi=0.0, theta_deg=10.0),
             "air": dict(mode="air", x=0.0, z=300.0, psi=0.0, y=80.0, V0=15.0)}[start_mode]
    # 30-minute cap so a forgotten open tab cannot grow the flight log (and its Python replay) without bound
    mission = dict(id="FREE", title="Free Flight", brief_short="Fly anywhere. T = Thermal Vision, X = X-Ray, H = help.",
                   time_limit=FREE_FLIGHT_MAX_S)
else:
    M = FLIGHT_MISSIONS[mid]
    env = dict(M["env"])
    start = dict(M["start"])
    mission = js_mission(M)

# ---------------- catapult (Category 6 → flight link) ----------------
launch = None
if start.get("mode") == "catapult":
    tk = ss.get("tank_for_launch")
    if not tk:
        st.warning("No charged tank yet: charge one in the Thermodynamics Lab (Catapult tab or Mission 2). "
                   "Using the default lab tank (800 kPa, 25 °C, 5 L) for now.")
        tk = dict(P=800e3, T=298.15, V=0.005, source="default")
    lc = LaunchConfig(V_tank=tk["V"], P_tank=tk["P"], T_tank=tk["T"], m_aircraft=p["mass"], theta_deg=10.0)
    try:
        lr = simulate_launch(lc)
        launch = dict(v=float(lr.v_launch), theta_deg=lc.theta_deg, rail_len=lc.stroke, t_stroke=float(lr.t_stroke),
                      P_tank=float(tk["P"]), T_tank=float(tk["T"]), V_tank=float(tk["V"]))   # tank kept for debrief re-runs
        st.info(f"Catapult armed from {tk.get('source', 'lab')} tank ({tk['P'] / 1e3:.0f} kPa, {tk['T'] - 273.15:.0f} °C): "
                f"launch speed **{lr.v_launch:.1f} m/s** over {lc.stroke:.1f} m "
                f"(sea-level stall speed ≈ {(2 * p['mass'] * 9.80665 / (1.225 * p['S'] * p['CLmax'])) ** 0.5:.1f} m/s). "
                "Press SPACE in the simulator.")
    except Exception as e:
        st.error(f"Catapult model failed: {e}")

if failed:
    st.warning("Pre-flight check: " + "; ".join(f"**{c[0]}** — {c[2]}" for c in failed) +
               ". You can still fly, but expect trouble.")

# ---------------- simulator ----------------
_act = garage.active(ss)
key_src = json.dumps(dict(b=ss.build, lv=_act["livery"], env=env, start=start, m=mid, l=launch, n=ss.flight_nonce), sort_keys=True, default=str)
sid = hashlib.md5(key_src.encode()).hexdigest()[:12]
b1, b2 = st.columns([1, 5])
if b1.button("↻ New flight (reset)", width="stretch"):
    ss.flight_nonce += 1
    st.rerun()
b2.markdown("Keys: **W/S** throttle · **↑/↓** pitch · **←/→** roll · **A/D** rudder · **T** thermal · **H** help")

st.session_state.setdefault("flight_seen", set())
ss.tut_flight_open = True                                      # tutorial step: the player reached the flight simulator
log = flight_sim(sid=sid, params=p, env=env, start=start, mission=mission, launch=launch,
                 settings=dict(invert=ss.settings.get("invert", False), assist=ss.settings.get("assist", True),
                               hints=ss.settings.get("hints", True),
                               thermal_scale=ss.settings.get("thermal_scale", "fixed"),
                               t_min=ss.settings.get("t_min", 0), t_max=ss.settings.get("t_max", 120),
                               quality=st.query_params.get("quality", ss.settings.get("quality", "auto")),
                               show_fps=bool(st.query_params.get("fps", "")) or ss.settings.get("show_fps", False),
                               dbg=st.query_params.get("dbg", ""), ui_mode=ui.mode()),
                 geo=garage.geometry(ss.build, _act["livery"]), key="flight_main")

# ---------------- authoritative replay + debrief record ----------------
if log and isinstance(log, dict) and log.get("sid") == sid and (sid, log.get("steps")) not in ss.flight_seen:
    ss.flight_seen.add((sid, log.get("steps")))
    t0 = time.perf_counter()
    rep = replay(log, p, env, start, launch, mission)
    t_rep = time.perf_counter() - t0
    cmp_ = compare(log.get("samples", {}), rep)
    log = compact_log(log)          # bounded session memory: samples dropped (compared above), inputs as one array
    ev = evaluate_flight(mid, rep, p, ss.build) if mid != "FREE" else None
    rec = dict(id=(ss.flights[-1]["id"] + 1) if ss.flights else 1, mission=mid, title=mission.get("title"), reason=log.get("reason"), sid=sid,
               build=dict(ss.build), livery=dict(_act["livery"]), aircraft=_act["name"], env=env, start=start, launch=launch, mission_def=mission, log=log,
               replay=rep, compare=cmp_, ev=ev, t_replay=t_rep, p=p)
    ss.flights.append(rec)
    if len(ss.flights) > MAX_FLIGHTS_KEPT:
        del ss.flights[: len(ss.flights) - MAX_FLIGHTS_KEPT]
    if ev:
        best = ss.mission_results.get(mid)
        if best is None or ev["score"] > best.get("score", -1):
            ss.mission_results[mid] = dict(score=ev["score"], success=ev["success"], flight=rec["id"])
    ss.last_flight = rec["id"]

if ss.flights and ss.flights[-1]["sid"] == sid:
    rec = ss.flights[-1]
    s = rec["replay"]["state"]
    st.markdown(f"### Flight ended: {rec['reason']}")
    kpi_row([("Flight time", s["t"], "s", 1), ("Distance", s["dist"], "m", 0), ("Energy drawn", s["E_chem"] / 1e3, "kJ", 2),
             ("Peak ESC", s["max_Te"] - 273.15, "°C", 1), ("Peak motor", s["max_Tm"] - 273.15, "°C", 1),
             ("Final SOC", s["soc"] * 100, "%", 1)])
    if rec["ev"]:
        ev = rec["ev"]
        st.markdown(f"#### {'MISSION SUCCESS' if ev['success'] else 'MISSION NOT COMPLETED'} · engineering score {ev['score']:.0f}/100")
        st.dataframe(ev["rows"], hide_index=True, width="stretch")
        st.markdown(ev["analysis"])
    mx = max((v["max_abs"] / max(v["scale"], 1e-9) for v in rec["compare"].values()), default=float("nan"))
    st.caption(f"Authoritative Python replay of {rec['log'].get('steps', 0)} physics steps took {rec['t_replay']:.2f} s; "
               f"largest browser-vs-Python difference: {mx:.2e} (relative). Evaluation uses the Python replay.")
    st.page_link(ss["_pages"]["debrief"], label="Open the Flight Recorder & Debrief →", icon="📼")
