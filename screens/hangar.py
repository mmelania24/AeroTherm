"""AIRCRAFT HANGAR: drag-and-drop assembly, live engineering summary, pre-flight checklist, Learn cards."""
from __future__ import annotations

import copy
import math

import pandas as pd
import streamlit as st

from components.hangar_builder import hangar
from engine.aircraft import build_params, readiness, performance_summary, level_flight, steady_temperatures
from engine.constants import G0
from game.catalog import CATALOG, SLOTS, DEFAULT_BUILD, BATTERY_POSITIONS
from viz.format import badges, kpi_row, K0
from viz.math_panels import solution, lumped_math

ss = st.session_state

PRESETS = {
    "ADT Trainer (default)": DEFAULT_BUILD,
    "Heavy-lift cargo": dict(DEFAULT_BUILD, fuselage="fus_cargo", wing="wing_cargo", motor="mot_pro", propeller="prop_15",
                             battery="bat_4s5000", esc="esc_80", cooling="cool_duct", payload_kg=1.5),
    "Speed racer": dict(DEFAULT_BUILD, wing="wing_sport", motor="mot_pro", propeller="prop_11", battery="bat_6s4000",
                        esc="esc_60", gear="gear_retract", cooling="cool_duct"),
    "Lightweight endurance": dict(DEFAULT_BUILD, motor="mot_eco", battery="bat_4s5000", cooling="cool_scoop"),
    "Budget build: tail-heavy, fix the CG!": dict(DEFAULT_BUILD, motor="mot_eco", battery="bat_3s2200", esc="esc_40", cooling="cool_none",
                                       battery_pos="fwd"),
}

st.markdown("## Aircraft Hangar")
st.markdown(badges("sssf", "trans", "course") + "&nbsp; Build your aircraft by **dragging parts onto the glowing slots**. "
            "Mass, centre of gravity, thrust, stall speed and the thermal behaviour of every component update live; the "
            "same configuration is flown in the simulator and analysed everywhere else.", unsafe_allow_html=True)


def _summary(build):
    try:
        p = build_params(build)
    except Exception as e:
        return None, None, str(e)
    W = p["mass"] * G0
    V_stall = math.sqrt(2 * W / (1.225 * p["S"] * p["CLmax"]))
    chk = readiness(p)
    fus = CATALOG["fuselage"][build["fuselage"]]
    from engine.propeller import prop_state
    T0 = prop_state(p["P_shaft_max"], p["eta_prof"], 0.0, 1.225, p["D_prop"])["T"]
    summ = dict(mass=p["mass"], x_cg=p["x_cg"], x_np=fus["x_le"] + 0.45 * p["chord"], cg_pct=100 * p["cg_mac"],
                cg_ok=0.15 <= p["cg_mac"] <= 0.35, TW=T0 / W, V_stall=V_stall, ready=all(c[1] for c in chk))
    return p, summ, None


# ---------------- presets & quick controls ----------------
q1, q2, q3, q4 = st.columns([2, 1.2, 1.2, 1])
with q1:
    pr = st.selectbox("Start from a preset (then customise by dragging)", ["—"] + list(PRESETS))
    if pr != "—" and st.button("Load preset", key="load_preset"):
        ss.build = copy.deepcopy(PRESETS[pr]); st.rerun()
fus_max = float(CATALOG["fuselage"].get(ss.build.get("fuselage"), {}).get("payload_max", 0.0))
# keep the widgets in step with the shared build (it can also change by drag-and-drop or presets)
_pay = float(min(ss.build.get("payload_kg", 0.0), fus_max))
if ss.get("hg_pay") != _pay:
    ss["hg_pay"] = _pay
if ss.get("hg_bpos") != ss.build.get("battery_pos", "mid"):
    ss["hg_bpos"] = ss.build.get("battery_pos", "mid")


def _set_pay():
    ss.build = dict(ss.build, payload_kg=float(ss.hg_pay))


def _set_bpos():
    ss.build = dict(ss.build, battery_pos=ss.hg_bpos)


with q2:
    st.slider("Payload in bay [kg]", 0.0, max(fus_max, 0.05), key="hg_pay", step=0.05, on_change=_set_pay,
              help="The payload bay limit depends on the fuselage.")
with q3:
    st.radio("Battery position", list(BATTERY_POSITIONS), horizontal=True, key="hg_bpos", on_change=_set_bpos,
             help="Or drag a battery onto the FWD / MID / AFT slots.")
with q4:
    if st.button("Reset to default", width="stretch"):
        ss.build = copy.deepcopy(DEFAULT_BUILD); st.rerun()

p, summ, err = _summary(ss.build)

# ---------------- drag-and-drop component ----------------
ret = hangar(ss.build, summ or {}, key="hangar_dd")
if ret and isinstance(ret, dict) and ret.get("n") != ss.get("_hangar_n"):
    ss["_hangar_n"] = ret.get("n")
    nb = dict(ret["build"])
    nb.setdefault("payload_kg", ss.build.get("payload_kg", 0.0))
    # payload must fit the (possibly new) fuselage
    nb["payload_kg"] = min(float(nb.get("payload_kg", 0.0)), CATALOG["fuselage"].get(nb.get("fuselage"), {}).get("payload_max", 0.0))
    if nb != ss.build:
        ss.build = nb
        st.rerun()

if err:
    st.error(f"Build incomplete: {err}")
    st.stop()

# ---------------- live summary ----------------
perf = performance_summary(p)
kpi_row([("Total mass", p["mass"], "kg", 3), ("CG", 100 * p["cg_mac"], "% MAC", 1), ("Static T/W", perf["TW"], "", 2),
         ("Stall speed", perf["V_stall"], "m/s", 1), ("Best-endurance V", perf.get("V_best_endurance") or float("nan"), "m/s", 1),
         ("Endurance (80 %)", perf.get("endurance_min", 0.0), "min", 0), ("Max level speed", perf.get("V_max") or float("nan"), "m/s", 1)])

cA, cB = st.columns([1.1, 1])
with cA:
    st.markdown("#### Pre-flight checklist")
    chk = readiness(p)
    for item, ok, why in chk:
        st.markdown(f"{'✅' if ok else '❌'} **{item}** — {why}")
    if all(c[1] for c in chk):
        st.success("Aircraft is airworthy. Charge the catapult tank in the Thermo Lab, then fly!")
        st.page_link(ss["_pages"]["flight"], label="Go fly →", icon="✈")
    else:
        st.warning("Fix the ❌ items (or fly anyway in Free Flight and see what happens).")
with cB:
    st.markdown("#### Thermal preview (steady state, sea level, 15 °C)")
    cr = perf.get("cruise")
    rows = []
    if cr:
        stc = steady_temperatures(p, cr)
        rows.append(dict(Condition=f"Cruise {cr['V']:.1f} m/s", Battery=stc["T_batt"] - K0, ESC=stc["T_esc"] - K0, Motor=stc["T_mot"] - K0))
    if perf.get("T_batt_full") is not None:
        rows.append(dict(Condition="Full throttle (climb)", Battery=perf["T_batt_full"] - K0, ESC=perf["T_esc_full"] - K0,
                         Motor=perf["T_mot_full"] - K0))
    rows.append(dict(Condition="Limit", Battery=p["T_lim_b"], ESC=p["T_lim_e"], Motor=p["T_lim_m"]))
    st.dataframe(pd.DataFrame(rows).round(1), hide_index=True, width="stretch")
    if perf.get("tau_esc"):
        st.caption(f"Time constants τ = mc/hA at full throttle: battery {perf['tau_batt']:.0f} s, ESC {perf['tau_esc']:.0f} s, "
                   f"motor {perf['tau_mot']:.0f} s. Steady temperatures are reached only after ≈ 3τ, so short bursts "
                   "of full power are absorbed by the components' heat capacity.")

# ---------------- worked solutions ----------------
names = p["names"]
items = []
fus = CATALOG["fuselage"][ss.build["fuselage"]]
for s_, pid in ss.build.items():
    if s_ in CATALOG and pid in CATALOG[s_]:
        pt = CATALOG[s_][pid]
        x = {"battery": BATTERY_POSITIONS[ss.build.get("battery_pos", "mid")], "fuselage": fus["x_cg"],
             "wing": fus["x_le"] + 0.45 * CATALOG["wing"][ss.build["wing"]]["chord"], "propeller": 0.0}.get(s_, SLOTS[s_][2])
        items.append((pt["name"], pt["mass"], x))
if p["payload"] > 0:
    items.append(("Payload", p["payload"], fus["x_payload"]))
M = sum(m for _, m, _ in items); Mx = sum(m * x for _, m, x in items)
solution("Centre of gravity (moment balance)", "Locate the aircraft's centre of gravity from the component masses and stations.",
         knowns=[(r"m_{\text{" + n.replace("%", "") + "}}", f"{m:.3f}", f"kg @ x = {x:.3f} m") for n, m, x in items],
         unknowns=["$x_{CG}$", "CG as % of mean aerodynamic chord"],
         assumptions=["Each part is a point mass at its station x (measured aft of the propeller plane)", "Rectangular wing: MAC = chord"],
         steps=[("Moment balance", r"x_{CG} = \frac{\sum m_i x_i}{\sum m_i}", ""),
                ("Substitution", rf"x_{{CG}} = \frac{{{Mx:.4f}\ \text{{kg·m}}}}{{{M:.3f}\ \text{{kg}}}} = {Mx / M:.4f}\ \text{{m}}", ""),
                ("Fraction of the chord", rf"\frac{{x_{{CG}} - x_{{LE}}}}{{c}} = \frac{{{Mx / M:.4f} - {fus['x_le']:.3f}}}{{{p['chord']:.3f}}} = {100 * p['cg_mac']:.1f}\ \%", "")],
         answer=rf"x_{{CG}} = {p['x_cg']:.3f}\ \text{{m}} = {100 * p['cg_mac']:.1f}\ \%\ \text{{MAC}}",
         interpretation=("The CG must sit ahead of the neutral point (≈ 45 % MAC here) for pitch stability; 15–35 % MAC is a "
                         "safe band. Moving the heavy battery forward moves the CG forward."), key="hg_cg")
W = p["mass"] * G0
solution("Stall speed and static thrust", "How slow can the aircraft fly, and can the propeller lift it off?",
         knowns=[("m", f"{p['mass']:.3f}", "kg"), ("S", f"{p['S']:.3f}", "m²"), (r"C_{L,max}", f"{p['CLmax']:.2f}", "-"),
                 (r"\rho", "1.225", "kg/m³"), (r"P_{shaft}", f"{p['P_shaft_max']:.0f}", "W"), ("D", f"{p['D_prop']:.3f}", "m")],
         unknowns=["$V_{stall}$", "Static thrust $T_0$"],
         assumptions=["Level flight: L = W", "Ideal actuator-disk propeller (momentum theory) with a profile-loss factor",
                      "Beyond AME 310: momentum theory is aerodynamics, but the propeller CV energy balance is a 1st-law SSSF balance"],
         steps=[("Lift = weight at maximum lift coefficient", r"V_{stall} = \sqrt{\frac{2W}{\rho S C_{L,max}}}", ""),
                ("Substitution", rf"V_{{stall}} = \sqrt{{\frac{{2({W:.2f})}}{{1.225({p['S']:.3f})({p['CLmax']:.2f})}}}} = {perf['V_stall']:.2f}\ \text{{m/s}}", ""),
                ("Propeller SSSF CV (static, KE term dominates)", r"\dot W_{shaft,ideal} = \dot m\frac{V_e^2}{2},\quad T = \dot m V_e \;\Rightarrow\; T_0 = (2\rho A P^2)^{1/3}", "")],
         answer=rf"V_{{stall}} = {perf['V_stall']:.1f}\ \text{{m/s}},\quad T_0/W = {perf['TW']:.2f}",
         interpretation="Heavier aircraft or smaller wings stall faster. A bigger propeller disk accelerates more air more gently, "
                        "which gives more static thrust per watt (less kinetic energy wasted in the slipstream).", key="hg_stall")
if cr:
    stc = steady_temperatures(p, cr)
    lumped_math("ESC", p["mc_esc"], cr["Q_esc"], stc["hA_e"], stc["T_esc"], cr["T_amb"], key="hg_esc")

# ---------------- Learn cards ----------------
st.markdown("#### Component Learn cards")
tabs = st.tabs([SLOTS[s][0] for s in ["propeller", "motor", "esc", "battery", "cooling", "wing", "fuselage", "gear"]])
for t, s_ in zip(tabs, ["propeller", "motor", "esc", "battery", "cooling", "wing", "fuselage", "gear"]):
    with t:
        rows = []
        for pid, pt in CATALOG[s_].items():
            rows.append({"Part": pt["name"] + ("  ← installed" if ss.build.get(s_) == pid else ""), "Mass [kg]": pt.get("mass"),
                         "Purpose": pt.get("purpose", ""), "Thermodynamics": pt.get("thermo", ""), "Pros": pt.get("pros", ""),
                         "Cons": pt.get("cons", "")})
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
st.caption("Catalog values are representative design values for a 1.3–2.0 m electric RC aircraft, chosen to be physically "
           "plausible; they are modelling inputs, not measurements of specific commercial products.")

if st.button("Save this build as a comparison case"):
    ss.cases.append(dict(kind="aircraft", name=f"Build {len([c for c in ss.cases if c.get('kind') == 'aircraft']) + 1}",
                         build=copy.deepcopy(ss.build)))
    st.success("Saved. Open Compare / What-If to overlay builds.")
