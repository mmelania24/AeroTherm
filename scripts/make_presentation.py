"""Build the presentation (presentation/AEROTHERM.pptx). Numbers are computed at build time, as in make_report.py.
    PYTHONPATH=. python scripts/make_presentation.py
"""
from __future__ import annotations

import json
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

from engine.launcher import LaunchConfig, simulate_launch
from engine.tank_system import FillConfig, simulate_fill
from engine.validation import run_all

ROOT = Path(__file__).resolve().parents[1]
RES, SHOTS = ROOT / "investigations" / "results", ROOT / "submission" / "screenshots"
OUT = ROOT / "presentation" / "AEROTHERM.pptx"

NAVY, PANEL = RGBColor(0x0A, 0x11, 0x24), RGBColor(0x12, 0x1C, 0x36)
CYAN, AMBER, RED = RGBColor(0x38, 0xBD, 0xF8), RGBColor(0xF5, 0x9E, 0x0B), RGBColor(0xEF, 0x44, 0x44)
WHITE, GREY = RGBColor(0xE8, 0xEE, 0xF7), RGBColor(0x94, 0xA3, 0xB8)

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]


def slide(title, kicker=None):
    s = prs.slides.add_slide(BLANK)
    bg = s.background.fill; bg.solid(); bg.fore_color.rgb = NAVY
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.12), prs.slide_height)
    bar.fill.solid(); bar.fill.fore_color.rgb = CYAN; bar.line.fill.background()
    if kicker:
        text(s, kicker.upper(), 0.5, 0.35, 12, 0.4, 13, CYAN, bold=True)
    text(s, title, 0.5, 0.65, 12.3, 0.9, 28, WHITE, bold=True)
    return s


def text(s, t, x, y, w, h, size=16, color=WHITE, bold=False, align=None):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    lines = t if isinstance(t, list) else [t]
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        r = p.add_run(); r.text = ln
        r.font.size = Pt(size); r.font.color.rgb = color; r.font.bold = bold; r.font.name = "Calibri"
        p.space_after = Pt(6)
        if align:
            p.alignment = align
    return tb


def bullets(s, items, x, y, w, h, size=17):
    return text(s, ["•  " + i for i in items], x, y, w, h, size)


def pic(s, path, x, y, w=None, h=None, border=True):
    kw = {}
    if w: kw["width"] = Inches(w)
    if h: kw["height"] = Inches(h)
    p = s.shapes.add_picture(str(path), Inches(x), Inches(y), **kw)
    if border:
        p.line.color.rgb = CYAN; p.line.width = Pt(1)
    return p


def kpi(s, label, value, x, y, color=CYAN):
    box = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(2.9), Inches(1.25))
    box.fill.solid(); box.fill.fore_color.rgb = PANEL; box.line.color.rgb = color
    text(s, label.upper(), x + 0.15, y + 0.1, 2.7, 0.4, 11, GREY, bold=True)
    text(s, value, x + 0.15, y + 0.45, 2.7, 0.7, 24, color, bold=True)


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


def main():
    base = simulate_fill(FillConfig()); sm = base.summary
    t_cut = base.events[0][0]
    L = simulate_launch(LaunchConfig(P_tank=sm["P_final"], T_tank=sm["T_final"], m_aircraft=2.085)).summary
    val = run_all(); npass, ntot = sum(v["passed"] for v in val), len(val)
    obs = json.loads((RES / "observations.json").read_text())
    mv = json.loads((RES / "mission_verification.json").read_text())

    # 1 title
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid(); s.background.fill.fore_color.rgb = NAVY
    hero = pic(s, SHOTS / "05_flight_chase.png", 0, 0, w=13.333, border=False)
    over = hero.height - prs.slide_height          # 16:10 screenshot on a 16:9 slide: crop the bottom (instrument row)
    if over > 0:
        hero.crop_bottom = over / hero.height; hero.height = prs.slide_height
    shade = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(4.3), prs.slide_width, Inches(3.2))
    shade.fill.solid(); shade.fill.fore_color.rgb = NAVY; shade.line.fill.background()
    text(s, "AEROTHERM", 0.6, 4.5, 12, 1, 54, CYAN, bold=True)
    text(s, "Interactive Aircraft Engineering & Thermodynamics Flight Simulator", 0.6, 5.45, 12, 0.6, 24, WHITE)
    text(s, "AME 310 · Category 6: SSSF devices + transient systems · Melania Mirijanian · Prof. Anita Penkova · "
            "December 2026", 0.6, 6.2, 12, 0.5, 15, GREY)
    notes(s, "AEROTHERM connects a Category 6 thermodynamic system, a compressor and aftercooler charging a tank, to "
             "the launch and flight of an electric RC aircraft.")

    # 2 problem
    s = slide("Problem: charge a pneumatic catapult, then fly what you built", "Problem statement")
    bullets(s, ["Category 6: SSSF devices (compressor, aftercooler) feeding a transient control volume (rigid tank)",
                "The tank powers a catapult that launches an electric RC aircraft (USC AeroDesign Team context)",
                "Question: how should the rig be operated, and how do thermodynamic and aircraft design choices "
                "change what the aircraft can do?",
                "Design principle from the brief: simulation = engine, interface = laboratory, missions = game"],
            0.5, 1.7, 6.3, 5, 18)
    loop = ["BUILD", "CHARGE", "LAUNCH + FLY", "DEBRIEF", "IMPROVE"]
    for i, w in enumerate(loop):
        y = 1.8 + i * 1.0
        b = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(8.0), Inches(y), Inches(4.2), Inches(0.75))
        b.fill.solid(); b.fill.fore_color.rgb = PANEL; b.line.color.rgb = AMBER if i == 1 else CYAN
        b.text_frame.text = w
        for p in b.text_frame.paragraphs:
            p.alignment = PP_ALIGN.CENTER
            for r in p.runs:
                r.font.size = Pt(18); r.font.bold = True; r.font.color.rgb = WHITE

    # 3 system
    s = slide("System: two SSSF devices charging a transient tank", "System description")
    pic(s, SHOTS / "03_lab_animated.png", 0.5, 1.6, w=8.2)
    bullets(s, ["① inlet → compressor (SSSF, Ẇ < 0)", "② → aftercooler (SSSF HX, Q̇ < 0)",
                "③ → rigid tank (transient USUF CV)", "Pressure switch, relief limit, vent / launch valve",
                "Cyan dashed = steady-flow CV · amber = transient CV", "Thermal Vision colours each CV by its "
                "computed temperature"], 9.0, 1.7, 4.0, 5, 16)

    # 4 model
    s = slide("Governing equations (course notation, SI units)", "Model")
    text(s, ["Compressor:   Ẇ = ṁ cp (T1 − T2),   T2s = T1 r^((k−1)/k),   T2 = T1 + (T2s − T1)/ηs",
             "Aftercooler:   T3 = T2 − ε (T2 − Tamb),   Q̇ = ṁ cp (T3 − T2)",
             "Tank (USUF):   dm/dt = ṁi − ṁe,   m cv dT/dt = Q̇ + ṁi (cp T3 − cv T) − ṁe R T,   P = mRT/V",
             "Integrated:   m2u2 − m1u1 = 1Q2 − 1W2 + Σ mi hi − Σ me he",
             "Exergy [beyond AME 310]:   Φ = m[(u − u0) + P0(v − v0) − T0(s − s0)]   (≠ U, ≠ launch energy)",
             "Propeller CV:   −Ẇshaft = ṁ (Ve² − V∞²)/2,   T = ṁ (Ve − V∞)",
             "Components:   m c dT/dt = Q̇gen − hA(V)(T − Tamb)   (same form as the well-stirred tank example)"],
         0.5, 1.7, 12.3, 4.2, 17, WHITE)
    text(s, "Assumptions: ideal gas, constant cp and cv (Table A.5), uniform tank state, ΔKE ≈ ΔPE ≈ 0 except in the "
            "launch nozzle and propeller, quasi-steady compressor with P2 = Ptank + ΔPline.", 0.5, 5.9, 12.3, 1, 15,
         AMBER)

    # 5 numerics
    s = slide("Numerical methods and architecture", "Numerics")
    bullets(s, ["Tank: SciPy solve_ivp, rtol 1e-10, split at every event (cut-off, vent), so no step crosses a "
                "discontinuity",
                "Independent fixed-step RK4 for the convergence study (observed order ≈ 4)",
                "Catapult: 6-state ODE (tank m,T; cylinder m,T; shuttle x,v), LSODA with end-of-stroke event",
                "Balances post-processed by trapezoid integration of saved fluxes, independent of the ODE state",
                "Flight: browser mirror at 1/120 s for 60 fps control; Python replays the input log authoritatively",
                "engine/ (no UI) → game/ (missions, scoring) → viz/ → components/ (Three.js, SVG) → screens/",
                "Memory bounded by design: solver work limits (2×10⁶ evaluations, 50 segments), fixed-size caches, "
                "recorder keeps 25 flights as compact arrays (143 s flight log 6.0 → 1.2 MB, replay bit-identical); "
                "6-round browser soak: server memory levelled at 209–217 MB"],
            0.5, 1.7, 12.3, 5.4, 17)

    # 6 baseline
    s = slide("Baseline charge and launch", "Results")
    kpi(s, "Cut-off reached", f"{t_cut:.1f} s", 0.5, 1.7)
    kpi(s, "Peak discharge T2", f"{sm['T2_max'] - 273.15:.0f} °C", 3.6, 1.7, RED)
    kpi(s, "Electrical work", f"{sm['W_elec_total'] / 1e3:.2f} kJ", 6.7, 1.7)
    kpi(s, "Stored exergy Φ", f"{sm['Phi_final'] / 1e3:.2f} kJ", 9.8, 1.7, AMBER)
    kpi(s, "P after cooling (180 s)", f"{sm['P_final'] / 1e3:.0f} kPa", 0.5, 3.2)
    kpi(s, "Second-law eff. ηII", f"{sm['eta_II']:.3f}", 3.6, 3.2, AMBER)
    kpi(s, "Launch speed", f"{L['v_launch']:.1f} m/s", 6.7, 3.2)
    kpi(s, "Aircraft KE / Φ stored", f"{100 * L['eta_launch_energy']:.1f} %", 9.8, 3.2, AMBER)
    bullets(s, [f"ṁ = 1 g/s, ηs = 0.75, ε = 0.70, 5 L tank, hA = 1.5 W/K, 800 kPa cut-off; "
                f"{sm['mass_added'] * 1e3:.2f} g admitted",
                f"Discharge exceeds the 200 °C limit → the lab shows a warning",
                f"Catapult: W_b = {L['W_b']:.0f} J, atmosphere {L['W_atm']:.0f} J, friction {L['W_fric']:.0f} J, "
                f"aircraft KE {L['KE_aircraft']:.0f} J; ΔΦ = {L['Phi_initial'] - L['Phi_final']:.0f} J ≥ useful work "
                f"{L['W_useful']:.0f} J (second law)"], 0.5, 4.8, 12.3, 2.5, 16)

    # 7-8 investigations
    for keys, ttl in ((("1", "2", "3"), "Investigations 1–3: pressure ratio, efficiency, wall heat transfer"),
                      (("4", "5a", "5b"), "Investigations 4–5: flow rate, initial state, aftercooler ε")):
        s = slide(ttl, "Investigations")
        for i, k in enumerate(keys):
            pic(s, RES / f"inv{k}.png", 0.5, 1.55 + i * 1.9, h=1.75)
        o = [obs[k[0]]["observations"][0] for k in keys]
        if keys[0] == "4":
            o = [obs["4"]["observations"][0], obs["5"]["observations"][0], obs["5"]["observations"][1]]
        text(s, o, 7.1, 1.6, 5.9, 5.6, 13, WHITE)
    s = slide("Investigations 6–8: payload, hot day + cooling, throttle strategy", "Investigations")
    for i, k in enumerate(("6", "7", "8")):
        pic(s, RES / f"inv{k}.png", 0.5, 1.55 + i * 1.9, h=1.75)
    text(s, [obs["6"]["observations"][0], obs["7"]["observations"][1], obs["8"]["observations"][0]],
         7.1, 1.6, 5.9, 5.6, 13, WHITE)

    # 10 missions
    s = slide("Missions: engineering scores, verified achievable", "Game layer")
    rows = [("M2 Under Pressure (lab)", f"{mv['lab_success']} / {mv['lab_total']} strategies succeed; best "
             f"{mv['lab_best'][0][4]} ({mv['lab_best'][0][5]} kJ)")]
    for r in mv["flight"]:
        rows.append((f"{r['mission']} · {r['plan']}", f"score {r['score']:.1f} · {r['t']:.0f} s · replay "
                     f"{'identical' if r['replay_identical'] else 'differs'}"))
    tb = s.shapes.add_table(len(rows) + 1, 2, Inches(0.5), Inches(1.6), Inches(8.0), Inches(4.8)).table
    for j, h in enumerate(("Mission / plan", "Verification")):
        tb.cell(0, j).text = h
    for i, (a, b) in enumerate(rows, 1):
        tb.cell(i, 0).text, tb.cell(i, 1).text = a, b
    for row in tb.rows:
        for c in row.cells:
            c.fill.solid(); c.fill.fore_color.rgb = PANEL
            for p in c.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(12); r.font.color.rgb = WHITE
    pic(s, SHOTS / "14_missions.png", 8.8, 1.6, w=4.1)
    text(s, "M5 finding: thermal time constants (4–8 min) exceed the mission length, so limits are not reached. "
            "Scored on margin instead and reported honestly.", 8.8, 4.3, 4.1, 2, 13, AMBER)

    # 11 validation
    s = slide(f"Validation: {npass}/{ntot} quantitative checks pass", "Validation")
    bullets(s, ["Analytic: insulated fill, fill with hA, evacuated-tank kTi limit, isothermal limit, blowdown, lumped "
                "exponential (rel 1e-6)",
                "Course problems reproduced: X4 compressor + aftercooler, insulated-fill formulas, sample 15 (0.5 %)",
                f"Conservation: tank mass residual {sm['mass_res_rel']:.1e}, energy {sm['energy_res_rel']:.1e} "
                "(trapezoid post-processing; halves ×4 with 2× sampling → quadrature, not model)",
                "Second law: Sgen ≥ 0 everywhere; stored exergy ≤ electrical work at every time",
                "Numerics: adaptive vs RK4, dt-halving order ≈ 4; JS flight vs Python replay max rel. diff 2.6e-7",
                "Not experimental: no hardware data. Stated on the Validation page"], 0.5, 1.7, 7.6, 5.5, 16)
    pic(s, SHOTS / "16_validation.png", 8.4, 1.7, w=4.6)

    # 12 interactive
    s = slide("Interactive laboratory", "Features")
    for (fn, x, y) in (("02_hangar.png", 0.5, 1.6), ("19_lab_what_changed.png", 6.9, 1.6),
                       ("21_thermal_vision_inspector.png", 0.5, 4.5), ("10_debrief_replay.png", 6.9, 4.5)):
        pic(s, SHOTS / fn, x, y, h=2.75)
    text(s, "3D drag-and-drop hangar · Lab console with What Changed · Thermal Vision inspector · Debrief from the "
            "Python replay", 0.5, 7.1, 12.3, 0.4, 13, GREY)

    # 13 learning
    s = slide("Learning by doing: predict, experiment, explain", "Features")
    pic(s, SHOTS / "20_lab_guided_experiment.png", 0.5, 1.6, h=2.75)
    pic(s, SHOTS / "22_lesson_explanation.png", 0.5, 4.5, h=2.75)
    bullets(s, ["Beginner and Engineering modes: one simulation, two levels of explanation",
                "First assignment (10 steps): each step completes only when the player has done it",
                "6 guided Lab experiments: the prediction is checked against the simulation, then explained "
                "with numbers from the two runs",
                "14 interactive lessons: predict → experiment → observe → understand → challenge",
                "Campaign of 7 missions; flight coach reacts to the computed state (stall, near a thermal limit)",
                "Professor Demo: 10 preconfigured scenes, computed live, about 5 minutes"],
            5.3, 1.7, 7.7, 5.5, 16)

    # 14 conclusions
    s = slide("Conclusions", "Summary")
    bullets(s, ["Stored internal energy is not available work: only "
                f"{100 * L['eta_launch_energy']:.0f} % of the stored exergy reaches the aircraft as kinetic energy",
                "Aftercooling lowers pressure for a fixed time but stores more mass for a fixed target",
                "Pressure sag after cut-off is worst for small non-zero wall cooling, not for insulated or well-cooled "
                "tanks",
                "The cheapest climb is not full throttle: high current raises I²R losses, a slow climb adds drag work",
                "Limitations: constant cp, lumped temperatures, representative part data, educational flight model, "
                "no experimental validation",
                "Live demo: streamlit run app.py → Professor Demo (ten steps, about five minutes)"], 0.5, 1.7, 12.3, 5.5, 18)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print("saved", OUT, len(prs.slides), "slides")


if __name__ == "__main__":
    main()
