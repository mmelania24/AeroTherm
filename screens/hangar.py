"""BUILD YOUR AIRCRAFT: character-creator style assembly on an empty platform or from a preset, with live
engineering statistics.  The aircraft built here is the one flown in every mission and in Free Flight."""
from __future__ import annotations

import copy

import pandas as pd
import streamlit as st

from components.builder_ui import builder
from engine.aircraft import build_params, readiness, performance_summary, steady_temperatures
from engine.constants import G0
from game import garage
from game.catalog import CATALOG, SLOTS, BATTERY_POSITIONS
from viz import ui
from viz.format import K0
from viz.math_panels import solution, lumped_math

ss = st.session_state
act = garage.active(ss)
ui.page_header("Build Your Aircraft", "Assemble an aircraft that can fly your mission, one part at a time.",
               eng_note="Every statistic is recalculated by engine/aircraft.py (mass and CG moment balance, level-flight "
                        "power required, drivetrain efficiency chain, lumped thermal steady states).")

# ---------------- start options: Build From Scratch / Customize a Preset ----------------
c1, c2, c3, c4 = st.columns([1.3, 1.5, 1.2, 3])
if c1.button("Build From Scratch", icon=":material/add_box:", help="A new aircraft on an empty platform."):
    garage.add(ss, "New aircraft", garage.EMPTY_BUILD, dict(garage.DEFAULT_LIVERY, name="New aircraft", number=f"N-{len(ss.garage) + 1:02d}"))
    ss.hangar_mode = "scratch"
    st.rerun()
with c2.popover("Customize a Preset", icon=":material/style:"):
    st.markdown("Start from a proven design, then change anything. The preset is saved as a new aircraft in My Aircraft.")
    for k, pr in garage.PRESETS.items():
        s_ = garage.stats(pr["build"])
        a1, a2 = st.columns([3, 1])
        a1.markdown(f"**{pr['title']}** · {pr['role']}  \n{pr['blurb']}  \n"
                    f"<span class='small'>{s_['mass']:.2f} kg · stall {s_['V_stall']:.1f} m/s · endurance {s_['endurance_min']:.0f} min (model)</span>",
                    unsafe_allow_html=True)
        if a2.button("Use", key=f"preset_{k}"):
            garage.add(ss, pr["title"], pr["build"], pr["livery"])
            ss.hangar_mode = "preset"
            st.rerun()
    st.markdown("**Custom Build** · start from an empty platform")
    if st.button("Custom Build", key="preset_custom"):
        garage.add(ss, "Custom Build", garage.EMPTY_BUILD, dict(garage.DEFAULT_LIVERY, name="Custom Build", number=f"C-{len(ss.garage) + 1:02d}"))
        ss.hangar_mode = "scratch"
        st.rerun()
if c3.button("Save a copy", icon=":material/content_copy:", help="Duplicate this aircraft in My Aircraft."):
    garage.duplicate(ss, act["id"])
    st.toast("Saved a copy in My Aircraft.")
c4.markdown(f"<div style='padding-top:6px;color:#9fb3c8'>Editing <b style='color:#fff'>{act['name']}</b> "
            f"({len(ss.garage)} aircraft in My Aircraft)</div>", unsafe_allow_html=True)

# ---------------- the builder ----------------
ev = builder(ss.build, act["livery"], act["id"], key="builder")
seen = ss.setdefault("_bld_seen", [])
if ev and isinstance(ev, dict) and ev.get("aid") == act["id"] and [ev.get("tok"), ev.get("n")] not in seen:
    seen.append([ev.get("tok"), ev.get("n")]); del seen[:-50]
    b = copy.deepcopy(ss.build)
    a_ = ev.get("action")
    if a_ == "install" and ev.get("slot") in CATALOG and ev.get("pid") in CATALOG[ev["slot"]]:
        b[ev["slot"]] = ev["pid"]
        if ev["slot"] == "fuselage":
            b["payload_kg"] = min(float(b.get("payload_kg") or 0.0), CATALOG["fuselage"][ev["pid"]]["payload_max"])
    elif a_ == "remove" and ev.get("slot") in garage.PART_SLOTS:
        if ev["slot"] == "fuselage":
            b = copy.deepcopy(garage.EMPTY_BUILD)
        else:
            b[ev["slot"]] = None
    elif a_ == "battery_pos" and ev.get("value") in BATTERY_POSITIONS:
        b["battery_pos"] = ev["value"]
    elif a_ == "payload":
        mx = CATALOG["fuselage"].get(b.get("fuselage") or "", {}).get("payload_max", 0.0)
        b["payload_kg"] = max(0.0, min(float(ev.get("value") or 0.0), mx))
    elif a_ == "livery" and isinstance(ev.get("livery"), dict):
        lv = {k: str(v)[:24] for k, v in ev["livery"].items() if k in garage.DEFAULT_LIVERY}
        act["livery"].update(lv)
        if lv.get("name", "").strip():
            act["name"] = lv["name"].strip()
    if b != ss.build:
        garage.set_build(ss, b)
    if garage.is_complete(ss.build) and ss.get("hangar_mode") == "scratch":
        ss.built_from_scratch = True
    st.rerun()

# ---------------- pre-flight check + what next ----------------
stt = garage.stats(ss.build)
k1, k2 = st.columns([1.2, 4])
if k1.button("Run pre-flight check", type="primary", icon=":material/fact_check:", disabled=not stt["complete"]):
    ss.tut_checked = True
    ss._show_check = True
if not stt["complete"]:
    k2.markdown(f"<div style='padding-top:6px;color:#c9d7e5'>Install the remaining required parts to run the check: "
                f"{', '.join(SLOTS[s][0] for s in garage.REQUIRED if not ss.build.get(s))}.</div>", unsafe_allow_html=True)
if ss.get("_show_check") and stt["complete"]:
    if stt.get("ready"):
        ui.callout("next", "Ready for flight", "Every pre-flight check passes. Take it up in Free Flight, or start the campaign.")
    else:
        bad = [c for c in stt.get("checks", []) if not c["ok"]]
        ui.callout("warn", "Needs attention", "<br>".join(f"✗ {c['item']}: {c['why']}" for c in bad) +
                   "<br>You can still fly it and see what happens.")
if stt["complete"]:
    ui.next_step("Fly this aircraft: Free Flight lets you try it with no objectives.", "flight", "Free Flight")

# ---------------- engineering details (progressive disclosure) ----------------
if not stt["complete"]:
    st.stop()
p = build_params(ss.build)
perf = performance_summary(p)
cr = perf.get("cruise")


def thermal_preview():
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



def worked_solutions():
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



def learn_cards():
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



if ui.eng() or st.toggle("Show engineering details: temperatures, worked solutions, part comparison", key="hg_eng_details"):
    st.markdown("### Engineering details")
    thermal_preview()
    worked_solutions()
    learn_cards()
