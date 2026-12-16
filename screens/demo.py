"""PROFESSOR DEMONSTRATION MODE: ten steps, about five minutes.

Each step loads a pre-configured scenario (real session state, computed by the engine) and opens the screen where it
is shown.  The numbers quoted on this page are computed live from the same engine.  The player's own aircraft are
kept: the demo adds its own aircraft to My Aircraft and can switch back afterwards.
"""
from __future__ import annotations

import json
import time

import pandas as pd
import streamlit as st

from engine.aircraft import build_params
from engine.constants import K_AIR
from engine.launcher import LaunchConfig, simulate_launch
from game import garage
from game import labexp as LX
from game.catalog import CATALOG, DEFAULT_BUILD
from game.missions import FLIGHT_MISSIONS, evaluate_lab_mission
from investigations.studies import META
from viz import cached, ui

ss = st.session_state
K0 = 273.15
DEMO_NAME, VAR_NAME = "Demo Trainer", "Demo Trainer · Premium motor"
VAR_BUILD = {**DEFAULT_BUILD, "motor": "mot_pro"}
M2_SET = dict(m_dot=1.0e-3, eta=0.92, eps=0.9, P_cut=760e3)       # the Mission 2 strategy shown in step 7


# ------------------------------------------------------------------------------------------------ live numbers
@st.cache_data(show_spinner=False, max_entries=4)
def _stats(build_json: str) -> dict:
    return garage.stats(json.loads(build_json))


@st.cache_data(show_spinner=False, max_entries=4)
def _swap(build_json: str, slot: str, pid: str) -> list:
    return garage.swap_deltas(json.loads(build_json), slot, pid)["rows"]


@st.cache_data(show_spinner=False, max_entries=2)
def _launch(build_json: str) -> dict:
    r = cached.fill(cached.fill_cfg())
    P, T = float(r.data["P"][-1]), float(r.data["T"][-1])
    p = build_params(json.loads(build_json))
    L = simulate_launch(LaunchConfig(V_tank=r.cfg["V_tank"], P_tank=P, T_tank=T, m_aircraft=p["mass"], theta_deg=10.0))
    Vs = (2 * p["mass"] * 9.80665 / (1.225 * p["S"] * p["CLmax"])) ** 0.5
    return dict(P=P, T=T, V=r.cfg["V_tank"], v=float(L.v_launch), Vs=Vs, ok=bool(L.ok))


@st.cache_data(show_spinner=False, max_entries=1)
def _m2() -> dict:
    _, ev = evaluate_lab_mission(M2_SET["m_dot"], M2_SET["eta"], M2_SET["eps"], M2_SET["P_cut"])
    return {k: v for k, v in ev.items() if k in ("success", "score", "rows")}


def _bj(b: dict) -> str:
    return json.dumps(b, sort_keys=True)


# ------------------------------------------------------------------------------------------------ scene setup
def _find(name: str, build: dict):
    for a in ss.garage:
        if a["name"] == name and a["build"] == build:
            return a
    return None


def _ensure_demo_aircraft(variant: bool = False) -> None:
    """Add (or reuse) the demo aircraft in My Aircraft and make it active.  The player's aircraft are never changed."""
    garage.init(ss)
    if "demo_prev_active" not in ss and ss.get("active_id"):
        ss.demo_prev_active = ss.active_id
    a = _find(DEMO_NAME, DEFAULT_BUILD) or garage.add(ss, DEMO_NAME, DEFAULT_BUILD, garage.PRESETS["adt"]["livery"],
                                                     make_active=False)
    garage.activate(ss, a["id"])
    if variant and not _find(VAR_NAME, VAR_BUILD):
        garage.add(ss, VAR_NAME, VAR_BUILD, garage.PRESETS["adt"]["livery"], make_active=False)


def _restore() -> None:
    aid = ss.pop("demo_prev_active", None)
    if aid and aid in [a["id"] for a in ss.garage]:
        garage.activate(ss, aid)


def _lab_standard(guided: bool) -> None:
    ss.fill_overrides = {}
    ss.lab_prev = None
    ss.lab_sync = True
    ss.lab_guided = guided


def _charge_tank() -> None:
    L = _launch(_bj(DEFAULT_BUILD))
    ss.tank_for_launch = dict(P=L["P"], T=L["T"], V=L["V"], source="Standard lab rig (demo)")


def s_build():
    _ensure_demo_aircraft(); ui.set_mode("beginner")


def s_trade():
    _ensure_demo_aircraft(); ui.set_mode("beginner")


def s_cat6():
    _ensure_demo_aircraft(); ui.set_mode("beginner")
    e = LX.EXP_BY_ID["aftercooler"]
    _lab_standard(guided=True)
    ss.fill_overrides = dict(e.base)
    ss.lab_exp_pick = e.title
    ss.lab_exp_run = e.id
    ss.pop(f"lab_pred_{e.id}", None)


def s_fly():
    _ensure_demo_aircraft(); ui.set_mode("beginner"); _charge_tank()
    ss.flight_mission = "FREE"; ss.ff_start = "catapult"; ss.flight_nonce = ss.get("flight_nonce", 0) + 1


def s_thermal():
    _ensure_demo_aircraft(); ui.set_mode("beginner")
    ss.flight_mission = "M5"; ss.flight_nonce = ss.get("flight_nonce", 0) + 1


def s_math():
    ui.set_mode("engineering"); _lab_standard(guided=False)


def s_mission():
    ui.set_mode("engineering"); _lab_standard(guided=False)


def s_compare():
    _ensure_demo_aircraft(variant=True); ui.set_mode("engineering")


def s_valid():
    ui.set_mode("engineering")


def s_inv():
    ui.set_mode("engineering"); ss.inv_pick = 5


def s_all():
    """Everything at once: demo aircraft + variant, standard rig, charged tank, Mission 1 selected, Beginner mode."""
    _ensure_demo_aircraft(variant=True); _lab_standard(guided=False); _charge_tank()
    ss.flight_mission = "M1"; ss.flight_nonce = ss.get("flight_nonce", 0) + 1
    ui.set_mode("beginner")
    ss.demo_step = STEPS[0]["label"]


# ------------------------------------------------------------------------------------------------ steps
STEPS = [
    dict(label="1 Build", t="0:00", title="Aircraft construction", page="hangar", setup=s_build,
         do=["Open the Hangar: the Demo Trainer is on the platform.",
             "Click the motor to remove it, then drag the <b>Economy 250 W</b> motor back onto the glowing slot.",
             "Point at the live panel: mass, balance (CG) and stall speed come from the engine."],
         say="Every part is a real model input: the same configuration drives the flight, thermal and mission models."),
    dict(label="2 Trade-offs", t="0:30", title="Component selection and engineering trade-offs", page="hangar", setup=s_trade,
         do=["Select the <b>Premium 500 W</b> motor (do not install it yet).",
             "Read the before → after deltas: every number is a recalculation, not a lookup."],
         say="More power costs mass: top speed and power-to-weight go up, the stall speed rises a little."),
    dict(label="3 Category 6", t="1:00", title="Operating the Category 6 integrated system", page="lab", setup=s_cat6,
         do=["The Lab opens in the guided experiment <b>Why cool the air before the tank?</b> (ε = 0).",
             "Ask the audience to predict, then turn the <b>Aftercooler fan</b> to 0.9.",
             "The aftercooler and tank light up; the gauges replay the new fill; the Why panel explains it."],
         say="Compressor and aftercooler are SSSF devices; the tank is a transient control volume. Cooler air is denser, "
             "so the same cut-off pressure holds more air."),
    dict(label="4 Fly", t="1:30", title="Interactive flight", page="flight", setup=s_fly,
         do=["Free Flight with a <b>catapult</b> start, armed with the tank from the standard lab run.",
             "Click the simulator, press <b>SPACE</b> to launch, then fly with the arrow keys and W/S.",
             "Esc pauses (summary + Restart)."],
         say="The launch speed comes from the tank's boundary work on the catapult piston: the lab result flies the plane."),
    dict(label="5 Thermal", t="2:00", title="Thermal Vision", page="flight", setup=s_thermal,
         do=["Mission 5: Desert Heat + Cooling Failure (hot, high field; cooling fails at 60 s).",
             "Press <b>T</b>, then click the ESC: Explain shows its state and the computed time to its limit.",
             "Switch the inspector to Energy flow / History."],
         say="Colours are the lumped-model temperatures, not decoration: I²R and efficiency losses heat each part."),
    dict(label="6 Equations", t="2:30", title="Interactive equation inspection", page="lab", setup=s_math,
         do=["Engineering mode: the Lab's Engineering Details panel is open.",
             "Open <b>Equations & substitutions</b>, drag the time slider: every equation is re-substituted.",
             "Click the compressor or tank on the rig for its live balance."],
         say="Each step follows the course method: knowns, assumptions, governing equation, substitution, result."),
    dict(label="7 Mission", t="3:00", title="Engineering mission", page="lab", setup=s_mission,
         do=["Lab → <b>Mission 2: Under Pressure</b>.",
             "Enter ṁ = 1.0 g/s, Premium compressor (η 0.92), ε = 0.90, cut-off 760 kPa, then run the attempt."],
         say="The mission is scored on fill time, hold pressure, compressor temperature and energy."),
    dict(label="8 Compare", t="3:30", title="Performance comparison", page="compare", setup=s_compare,
         do=["Compare → <b>Saved aircraft builds</b>: Demo Trainer vs the Premium-motor variant, side by side.",
             "Optional: after any flight, Debrief → <b>Change one decision</b> re-runs the same flight with one part changed."],
         say="Same airframe, one decision changed: the table is recomputed from the engine for both aircraft."),
    dict(label="9 Validation", t="4:00", title="Numerical validation", page="validation", setup=s_valid,
         do=["Validation runs every check live: analytical solutions, course examples, conservation residuals, "
             "solver convergence order, limiting cases."],
         say="Failures would be shown, never hidden."),
    dict(label="10 Investigations", t="4:30", title="Investigation results", page="investigations", setup=s_inv,
         do=["Investigations opens on <b>Inv 5 · aftercooler effectiveness</b> (fixed duration and fixed target).",
             "Each study shows question → hypothesis → method → results → observations → limitations."],
         say="The same rig, two experimental designs, two different conclusions: the method matters."),
]
LABELS = [s["label"] for s in STEPS]


def _go(i: int) -> None:
    ss.demo_step = LABELS[i]


# ------------------------------------------------------------------------------------------------ page
ui.page_header("Professor Demo", "Show the strongest features in about five minutes. Each step loads a real, "
               "pre-configured scenario and opens the right screen; the numbers below are computed live.")

garage.init(ss)
c1, c2, c3 = st.columns([1.4, 1.4, 1.2])
c1.button("Load the whole demo", type="primary", on_click=s_all, width="stretch", key="demo_all",
          help="Adds the Demo Trainer (and a Premium-motor variant) to My Aircraft, resets the lab rig, charges the "
               "catapult tank from the standard lab run and selects Mission 1. Your own aircraft are kept.")
prev = next((a for a in ss.garage if a["id"] == ss.get("demo_prev_active")), None)
if prev and prev["id"] != ss.get("active_id"):
    c2.button(f"Switch back to {prev['name']}", on_click=_restore, width="stretch", key="demo_restore")
else:
    c2.caption(f"Active aircraft: **{garage.active(ss)['name']}**")


@st.fragment(run_every=1.0)
def _clock():
    t0 = ss.get("demo_t0")
    if t0 is None:
        st.button("Start the 5-minute clock", key="demo_clock_go", width="stretch",
                  on_click=lambda: ss.update(demo_t0=time.time()))
        return
    el = time.time() - t0
    m, s = divmod(int(el), 60)
    i = LABELS.index(ss.get("demo_step", LABELS[0]))
    plan = STEPS[i]["t"]
    st.markdown(f'<div class="at-clock{" over" if el > 300 else ""}">{m}:{s:02d}<span>step {i + 1} planned at {plan}'
                f' · target 5:00</span></div>', unsafe_allow_html=True)
    st.button("Reset clock", key="demo_clock_reset", on_click=lambda: ss.pop("demo_t0", None))


with c3:
    _clock()

if ss.get("demo_step") not in LABELS:
    ss.demo_step = LABELS[0]
st.radio("Step", LABELS, key="demo_step", horizontal=True, label_visibility="collapsed")
i = LABELS.index(ss.demo_step)
S = STEPS[i]

with st.container(border=True, key="demo_card"):
    st.markdown(f'<div class="at-demo-h"><span>{S["t"]}</span>Step {i + 1} of {len(STEPS)}: {S["title"]}</div>',
                unsafe_allow_html=True)
    left, right = st.columns([1.15, 1])
    with left:
        ui.callout("what", "Do", "<ul style='margin:4px 0 0 18px;padding:0'>" + "".join(f"<li>{x}</li>" for x in S["do"]) + "</ul>")
        ui.callout("why", "Say", S["say"])
        if st.button(f"Set up this scene and open {ui.PAGE_NAMES.get(S['page'], S['page'])}", type="primary",
                     on_click=S["setup"], key=f"demo_go_{i}", width="stretch"):
            st.switch_page(ss["_pages"][S["page"]])
    with right:
        st.markdown("**Live numbers for this scene** (computed now by the engine)")
        bj = _bj(DEFAULT_BUILD)
        if i == 0:
            s0 = _stats(bj)
            st.dataframe(pd.DataFrame([("Mass", f"{s0['mass']:.3f} kg"), ("Stall speed", f"{s0['V_stall']:.2f} m/s"),
                                       ("Top speed", f"{s0['V_max']:.1f} m/s"), ("CG", f"{s0['cg_mac']:.1f} % MAC"),
                                       ("Endurance (cruise)", f"{s0['endurance_min']:.0f} min"),
                                       ("Battery energy", f"{s0['energy_Wh']:.1f} Wh")], columns=["Demo Trainer", "Value"]),
                         hide_index=True, width="stretch")
        elif i == 1:
            rows = _swap(bj, "motor", "mot_pro")
            st.caption(f"{CATALOG['motor']['mot_eco']['name']} → {CATALOG['motor']['mot_pro']['name']}")
            st.dataframe(pd.DataFrame([(r["label"], f"{r['after']:.{r['dec']}f} {r['unit']}",
                                        "" if r["delta"] is None else f"{r['delta']:+.{r['dec']}f}") for r in rows],
                                      columns=["Quantity", "After", "Change"]), hide_index=True, width="stretch")
        elif i == 2:
            e = LX.EXP_BY_ID["aftercooler"]
            ra, rb = cached.fill(cached.fill_cfg(**e.base)), cached.fill(cached.fill_cfg(**{**e.base, **e.target}))
            ex = LX.explain(ra, rb)
            ma, mb = LX.metrics(ra), LX.metrics(rb)
            st.markdown(f"Answer the simulation gives: **{e.options[LX.exp_answer(e, ma, mb)]}**")
            for k, t in ex["lines"]:
                if k == "why":
                    st.markdown(f"- {t}", unsafe_allow_html=True)
        elif i == 3:
            L = _launch(bj)
            st.dataframe(pd.DataFrame([("Tank after the standard fill", f"{L['P'] / 1e3:.0f} kPa, {L['T'] - K0:.1f} °C, {L['V'] * 1e3:.0f} L"),
                                       ("Catapult launch speed", f"{L['v']:.1f} m/s"),
                                       ("Sea-level stall speed", f"{L['Vs']:.2f} m/s"),
                                       ("Launch / stall", f"{L['v'] / L['Vs']:.2f}")], columns=["Quantity", "Value"]),
                         hide_index=True, width="stretch")
        elif i == 4:
            M = FLIGHT_MISSIONS["M5"]
            env = M["env"]
            st.dataframe(pd.DataFrame([("Day", f"ISA {env['dT']:+.0f} K, field elevation {env['elev']:.0f} m"),
                                       ("Runway surface", f"{env['T_ground'] - K0:.0f} °C"),
                                       ("Cooling failure", f"at t = {env['cool_fail']['t']:.0f} s, cooling drops to "
                                                           f"{100 * env['cool_fail']['factor']:.0f} %")],
                                      columns=["Mission 5 setting", "Value"]), hide_index=True, width="stretch")
            s0 = _stats(bj)
            st.caption(f"Standard day, full throttle (steady state): ESC {s0['T_esc_full'] - K0:.0f} °C of "
                       f"{s0['T_lim_e'] - K0:.0f} °C limit, motor {s0['T_mot_full'] - K0:.0f} °C of {s0['T_lim_m'] - K0:.0f} °C.")
        elif i == 5:
            r = cached.fill(cached.fill_cfg())
            d, c = r.data, r.cfg
            j = int(min(range(len(r.t)), key=lambda n: abs(r.t[n] - 10.0)))
            rr, T1 = float(d["r"][j]), c["T_in"]
            T2s = T1 * rr ** ((K_AIR - 1) / K_AIR)
            T2 = T1 + (T2s - T1) / c["eta_s"]
            st.markdown(f"Compressor at t = {r.t[j]:.1f} s of the standard fill:")
            st.latex(rf"T_{{2s}} = T_1 r^{{(k-1)/k}} = {T1:.2f}\times{rr:.3f}^{{{(K_AIR - 1) / K_AIR:.4f}}} = {T2s:.1f}\ \mathrm{{K}}")
            st.latex(rf"T_2 = T_1 + \frac{{T_{{2s}}-T_1}}{{\eta_s}} = {T1:.2f} + \frac{{{T2s:.1f}-{T1:.2f}}}{{{c['eta_s']:.2f}}} = {T2:.1f}\ \mathrm{{K}}")
            st.caption(f"Solver value at the same instant: T₂ = {float(d['T2'][j]):.1f} K.")
        elif i == 6:
            m2 = _m2()
            st.markdown(f"**{'MISSION SUCCESS' if m2['success'] else 'MISSION FAILED'}**, engineering score "
                        f"**{m2['score']:.0f} / 100** with this strategy.")
            st.dataframe(pd.DataFrame(m2["rows"]), hide_index=True, width="stretch")
        elif i == 7:
            rows = []
            for nm, b in ((DEMO_NAME, DEFAULT_BUILD), (VAR_NAME, VAR_BUILD)):
                s0 = _stats(_bj(b))
                rows.append({"Aircraft": nm, "Mass [kg]": round(s0["mass"], 3), "Top speed [m/s]": round(s0["V_max"], 1),
                             "Stall [m/s]": round(s0["V_stall"], 2), "Power/weight [W/kg]": round(s0["P_to_W"]),
                             "Endurance [min]": round(s0["endurance_min"])})
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        elif i == 8:
            if ss.get("demo_val_run"):
                vrows, dt = cached.validation()
                n = sum(1 for x in vrows if x["passed"])
                st.metric("Checks passed", f"{n} / {len(vrows)}", help=f"Suite run time {dt:.1f} s")
            else:
                st.button("Run the validation suite now (a few seconds)", key="demo_val",
                          on_click=lambda: ss.update(demo_val_run=True))
        elif i == 9:
            st.caption(META[5]["title"])
            if ss.get("demo_inv_run"):
                _, obs = cached.investigation(5)
                for o in obs:
                    st.markdown(f"- {o}")
            else:
                st.button("Run Investigation 5 now", key="demo_inv", on_click=lambda: ss.update(demo_inv_run=True))
    n1, n2, _ = st.columns([1, 1, 4])
    n1.button("← Previous", on_click=_go, args=(max(i - 1, 0),), disabled=i == 0, key="demo_prev", width="stretch")
    n2.button("Next →", on_click=_go, args=(min(i + 1, len(STEPS) - 1),), disabled=i == len(STEPS) - 1, key="demo_next",
              width="stretch")

with st.expander("All ten steps at a glance"):
    st.dataframe(pd.DataFrame([(s["t"], s["title"], ui.PAGE_NAMES.get(s["page"], s["page"])) for s in STEPS],
                              columns=["Time", "Step", "Screen"]), hide_index=True, width="stretch")
