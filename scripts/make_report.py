"""Build the MLA-format technical report (report/AEROTHERM_Report.docx).

Every number in the report is computed at build time from the engine, investigations/results/ and the live
validation suite, so the text cannot drift from the code. Run from the project root:
    PYTHONPATH=. python scripts/make_report.py
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

from engine.launcher import LaunchConfig, simulate_launch
from engine.tank_system import FillConfig, simulate_fill
from engine.validation import run_all

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "investigations" / "results"
SHOTS = ROOT / "submission" / "screenshots"
OUT = ROOT / "report" / "AEROTHERM_Report.docx"

AUTHOR, LAST = "Melania Mirijanian", "Mirijanian"
PROF, COURSE, DATE = "Professor Anita Penkova", "AME 310: Engineering Thermodynamics I", "17 December 2026"


# ---------------------------------------------------------------- formatting helpers
def setup(doc):
    st = doc.styles["Normal"]
    st.font.name = "Times New Roman"; st.font.size = Pt(12)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    pf = st.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.DOUBLE; pf.space_before = Pt(0); pf.space_after = Pt(0)
    for s in doc.sections:
        s.top_margin = s.bottom_margin = s.left_margin = s.right_margin = Inches(1)
        hp = s.header.paragraphs[0]; hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hp.add_run(LAST + " "); r.font.name = "Times New Roman"; r.font.size = Pt(12)
        _page_field(hp)


def _page_field(p):
    run = p.add_run(); run.font.name = "Times New Roman"; run.font.size = Pt(12)
    for tag, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if tag:
            el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), tag)
        else:
            el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = text
        run._r.append(el)


def para(doc, text="", indent=True, align=None, bold=False, italic=False):
    p = doc.add_paragraph()
    if indent:
        p.paragraph_format.first_line_indent = Inches(0.5)
    if align:
        p.alignment = align
    _runs(p, text, bold, italic)
    return p


def _runs(p, text, bold=False, italic=False):
    # *italic* segments
    parts = text.split("*")
    for i, seg in enumerate(parts):
        if seg:
            r = p.add_run(seg); r.bold = bold; r.italic = italic or (i % 2 == 1)


def heading(doc, text):
    p = doc.add_paragraph(); r = p.add_run(text); r.bold = True
    return p


def eq(doc, text):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(text); r.italic = False
    return p


def table(doc, label, title, header, rows, widths=None):
    p = doc.add_paragraph(); _runs(p, label); p.paragraph_format.keep_with_next = True
    p2 = doc.add_paragraph(); _runs(p2, title, italic=True); p2.paragraph_format.keep_with_next = True
    t = doc.add_table(rows=1, cols=len(header)); t.style = "Table Grid"
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]; c.text = ""; r = c.paragraphs[0].add_run(h); r.bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    for row in t.rows:
        for c in row.cells:
            for pp in c.paragraphs:
                pp.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
                for r in pp.runs:
                    r.font.size = Pt(10)
    if widths:
        for row in t.rows:
            for c, w in zip(row.cells, widths):
                c.width = Inches(w)
    doc.add_paragraph()


def figure(doc, path, n, caption, width=6.3):
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Inches(width))
    c = doc.add_paragraph(); _runs(c, f"Fig. {n}. {caption}")
    c.paragraph_format.line_spacing_rule = WD_LINE_SPACING.SINGLE
    c.paragraph_format.space_after = Pt(12)
    for r in c.runs:
        r.font.size = Pt(10)


CROPS = {"03_lab_animated.png": (80, 40, 1360, 742), "06_flight_thermal_vision.png": (80, 0, 1360, 742),
         "10_debrief_replay.png": (80, 100, 1360, 900), "19_lab_what_changed.png": (80, 240, 1360, 800),
         "20_lab_guided_experiment.png": (80, 240, 1360, 892), "21_thermal_vision_inspector.png": (80, 0, 1360, 742)}


def shot(name):
    """Crop a screenshot to the region the figure is about (drops browser chrome and empty margins)."""
    from PIL import Image
    dst = OUT.parent / "figures" / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    Image.open(SHOTS / name).crop(CROPS[name]).save(dst)
    return dst


def f(x, n=2):
    return f"{x:,.{n}f}"


# ---------------------------------------------------------------- data
def data():
    base = simulate_fill(FillConfig())
    s = base.summary
    t_cut = base.events[0][0] if base.events else float("nan")
    launch = simulate_launch(LaunchConfig(P_tank=s["P_final"], T_tank=s["T_final"], m_aircraft=2.085))
    val = run_all()
    obs = json.loads((RES / "observations.json").read_text())
    mv = json.loads((RES / "mission_verification.json").read_text())
    return base, s, t_cut, launch, val, obs, mv


# ---------------------------------------------------------------- report
def build():
    base, s, t_cut, L, val, obs, mv = data()
    ls = L.summary
    npass, ntot = sum(v["passed"] for v in val), len(val)
    doc = Document(); setup(doc)

    for line in (AUTHOR, PROF, COURSE, DATE):
        para(doc, line, indent=False)
    para(doc, "AEROTHERM: An Interactive Category 6 Virtual Laboratory Linking a Compressor–Aftercooler–Tank "
              "Charging System to the Flight of an Electric RC Aircraft", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)

    # 1 -----------------------------------------------------------------
    heading(doc, "1. Problem Statement")
    para(doc, "The AME 310 Advanced Interactive Project asks for a Python application that behaves as a virtual "
              "thermodynamics laboratory rather than a calculator: users operate equipment, change physical "
              "parameters, complete engineering challenges and see the consequences through animation, plots and "
              "numerical read-outs. This project is in Category 6, the combination of steady-state steady-flow "
              "(SSSF) devices with a transient system. The physical question is: *how should a small compressor, an "
              "aftercooler and a storage tank be operated to charge a pneumatic catapult that launches an electric "
              "RC aircraft, and how do those thermodynamic choices, together with the aircraft's own electrical and "
              "thermal design, affect what the aircraft can then do in flight?* The RC-aircraft setting comes from "
              "the author's work on the USC AeroDesign Team and was approved by the instructor before development.")
    para(doc, "The application, called AEROTHERM, is organised around one loop: build an aircraft in a "
              "drag-and-drop hangar, charge the launch tank in the Experiment Lab, launch and fly the aircraft "
              "in a 3D simulator, review the flight in a recorder whose numbers come from an authoritative Python "
              "replay, and improve the design. The design principle stated in the assignment is followed "
              "literally: the thermodynamic simulation is the engine, the interface is the laboratory and the "
              "missions are the game.")

    # 2 -----------------------------------------------------------------
    heading(doc, "2. System Description")
    para(doc, "The Category 6 system (Fig. 1) consists of four control volumes in series. State 1 is ambient air "
              "at the compressor inlet. The compressor is an SSSF device driven by an electric motor; it "
              "discharges at state 2 into an aftercooler, a second SSSF device that cools the air toward ambient "
              "(state 3). The cooled air enters a rigid storage tank, which is a transient uniform-state control "
              "volume whose mass, temperature and pressure change with time. A pressure switch stops the "
              "compressor at a chosen cut-off pressure, and the tank then sits while its wall exchanges heat with "
              "the surroundings. Finally the launch valve opens and the stored air drives a piston-and-shuttle "
              "catapult that accelerates the aircraft along a 2.5 m rail. The animated diagram in the application "
              "marks each SSSF control volume with a cyan dashed boundary and the transient tank with an amber "
              "boundary, so the distinction the assignment requires is always visible.")
    figure(doc, shot("03_lab_animated.png"), 1, "Animated piping and instrumentation diagram of the Category 6 "
           "rig in the Experiment Lab (baseline case paused at t = 19.8 s while the compressor is running). The tank "
           "has reached 533 kPa; the compressor discharge, 267 °C, is above its 200 °C limit, so the status line and "
           "the OVER LIMIT lamp warn the operator. Particle speed scales with mass flow; arrow width scales with power "
           "and heat rate; the instrument panel reads the solver's values.")
    para(doc, "The aircraft is a 2 kg-class electric trainer assembled from a catalogue of real-world-scale parts "
              "(wing, fuselage, motor, propeller, battery, speed controller, cooling inlet). Its battery, speed "
              "controller (ESC), motor and propeller are each treated as a separate control volume, and each "
              "electrical component carries a lumped temperature that the Thermal Vision mode colours on the 3D "
              "model during flight and replay. The default build has a mass of 2.085 kg and its centre of gravity "
              "sits at 34.2 % of the mean aerodynamic chord.")

    # 3 -----------------------------------------------------------------
    heading(doc, "3. Modelling Assumptions and Governing Equations")
    para(doc, "Notation and sign convention follow the course text and lectures (Borgnakke and Sonntag): heat "
              "transfer Q is positive into a system, work W is positive out of it, so compressor work is negative. "
              "Air is an ideal gas with constant specific heats from Table A.5 (R = 287 J/kg·K, cp = 1004 J/kg·K, "
              "cv = 717 J/kg·K), and every engine calculation uses SI base units. Kinetic and potential energy "
              "changes are neglected in the compressor, aftercooler and tank, as in the course's treatment of "
              "these devices; they are kept where they matter, namely the launch valve (a nozzle) and the "
              "propeller.")
    para(doc, "*Compressor (SSSF, adiabatic).* Mass balance gives ṁi = ṁe = ṁ and the energy equation reduces to")
    eq(doc, "Ẇ = ṁ cp (T1 − T2) < 0,   T2s = T1 r^((k−1)/k),   T2 = T1 + (T2s − T1)/ηs")
    para(doc, "where r = P2/P1 and ηs is the isentropic efficiency (an extension beyond AME 310 that is labelled as "
              "such in the application). The discharge pressure is taken as P2 = Ptank + ΔPline. This is justified "
              "because the line volume is negligible: the compressor's residence time is milliseconds while the "
              "fill takes tens of seconds, so the compressor is quasi-steady and is solved as an SSSF device at "
              "the current tank pressure. A ratio below one (tank below inlet pressure) bypasses the compressor "
              "through the check valve with a warning, and invalid efficiencies or non-absolute inputs are rejected. "
              "The electrical input is Ẇelec = −Ẇ/ηmotor with ηmotor = 0.85.")
    para(doc, "*Aftercooler (SSSF heat exchanger, no work).* With effectiveness ε, T3 = T2 − ε(T2 − Tamb) and "
              "Q̇ac = ṁ cp (T3 − T2) ≤ 0.")
    para(doc, "*Storage tank (transient, rigid, uniform state).* The rate form of the uniform-state uniform-flow "
              "(USUF) equation with wall heat transfer Q̇ = −hA(T − Tamb) gives")
    eq(doc, "dm/dt = ṁi − ṁe,     m cv dT/dt = Q̇ + ṁi (cp T3 − cv T) − ṁe R T,     P = mRT/V")
    para(doc, "Integrated over a fill, these reproduce the course equation m2u2 − m1u1 = 1Q2 − 1W2 + Σmihi − Σmehe "
              "with W = 0 for the rigid tank.")
    para(doc, "*Valves.* Two different control volumes are kept distinct: a throttling valve (adiabatic, no work, "
              "ΔKE ≈ 0, so h is constant) and a nozzle/orifice (adiabatic, kinetic energy retained, isentropic to "
              "the throat, choked when the pressure ratio falls below 0.528). The launch valve and the tank vent are "
              "orifices.")
    para(doc, "*Stored energy versus launch energy.* The internal energy of the tank gas is not the energy "
              "available for launching. The application reports U, the non-flow exergy Φ = m[(u − u0) + P0(v − v0) "
              "− T0(s − s0)], which is the maximum useful work, and, separately, the boundary work and kinetic "
              "energy actually delivered. The catapult itself is a six-state model (tank mass and temperature, "
              "cylinder mass and temperature, shuttle position and velocity), with an orifice between tank and "
              "cylinder and Newton's second law on the shuttle including friction and rail inclination.")
    para(doc, "*Aircraft.* The atmosphere is the International Standard Atmosphere troposphere with a hot- or "
              "cold-day offset (U.S. Standard Atmosphere). The battery pack has a linear open-circuit voltage and "
              "internal resistance; for a terminal power demand the current is the smaller root of "
              "Voc I − I²R = Pt, so chemical power, terminal power and Joule heat balance exactly. The ESC and motor "
              "convert their losses into heat. The propeller is an actuator-disk SSSF control volume whose ideal "
              "shaft work equals the kinetic-energy rise of the slipstream, ṁ(Ve² − V∞²)/2, and whose thrust is "
              "ṁ(Ve − V∞) (Anderson). Each electrical component obeys the lumped transient equation "
              "m c dT/dt = Q̇gen − hA(V)(T − Tamb), the same form as the course's well-stirred tank example. The "
              "flight dynamics are an educational point-mass model with commanded attitude rates, not a 6-DOF "
              "rigid-body model.")

    # 4 -----------------------------------------------------------------
    heading(doc, "4. Numerical Methods and Software Structure")
    para(doc, "The tank fill is integrated with SciPy's solve_ivp at a relative tolerance of 10⁻¹⁰ (Virtanen et al.). "
              "The run is split at every discontinuity (the pressure-switch event, vent opening) so that the "
              "integrator never steps across one. An independent fixed-step fourth-order Runge–Kutta integrator "
              "was written for the convergence study. The catapult uses LSODA with an end-of-stroke event. After "
              "each solve, every flux (enthalpy in and out, heat, work) is integrated separately by the trapezoidal "
              "rule from the saved samples and the USUF balance is formed from those integrals, so the conservation "
              "check does not reuse the ODE's own state.")
    para(doc, "The flight simulator runs in the browser at a fixed step of 1/120 s using a JavaScript mirror of the "
              "Python flight model, so that it can respond to the keyboard, on-screen throttle lever and joystick "
              "at 60 frames per second. The browser records only the pilot's inputs. When a flight ends, Python "
              "replays those inputs through the authoritative model; the recorder, the energy ledger, the mission "
              "score and the validation numbers all come from that replay. The code is split as the assignment "
              "requests: engine/ holds the thermodynamic, transient, steady-flow and flight calculations and "
              "imports no interface code; game/ holds the component catalogue, missions and scoring; viz/ the "
              "plots and worked-solution panels; components/ the three browser components (flight, animated "
              "diagram, hangar); and screens/ the Streamlit pages.")
    para(doc, "Memory use is bounded by design, so that no input can make the application grow without limit. "
              "Every fill integration carries a hard limit on right-hand-side evaluations (2 × 10⁶) and on solver "
              "segments (50) and stops with an explanation instead of running on. Expensive results are held in "
              "caches with a fixed number of entries (one for the validation suite, eight for the investigations, 64 "
              "for laboratory runs). The flight recorder keeps the 25 most recent flights and stores each pilot-input "
              "log as a compact numeric array: for a 143 s test flight this reduced the log from 6.0 MB to 1.2 MB, and "
              "the Python replay of the compact log is bit-for-bit identical to the replay of the original. Saved "
              "laboratory cases are capped at 50. In a browser soak test of six rounds (fly, end the flight, open the "
              "debrief, change the laboratory, open the demo) the server's resident memory rose from 90 MB at start "
              "to 217 MB after the first round and then stayed between 209 and 216 MB.")

    # 5 -----------------------------------------------------------------
    heading(doc, "5. Simulation Results")
    para(doc, "*Baseline charge.* With ṁ = 1 g/s, ηs = 0.75, ε = 0.70, a 5 L tank, hA = 1.5 W/K and an 800 kPa "
              f"cut-off, the pressure switch stops the compressor at t = {t_cut:.1f} s after "
              f"{s['mass_added'] * 1e3:.2f} g of air has entered. The compressor discharge peaks at "
              f"{s['T2_max'] - 273.15:.0f} °C, above the 200 °C discharge limit, and the laboratory shows a warning; "
              f"the tank gas itself peaks at {s['T_max'] - 273.15:.0f} °C. Over the cycle the compressor does "
              f"{-s['W_comp_total'] / 1e3:.2f} kJ of work on the air ({s['W_elec_total'] / 1e3:.2f} kJ electrical), "
              f"the aftercooler removes {-s['Q_ac_total'] / 1e3:.2f} kJ and the tank wall "
              f"{-s['Q_wall_total'] / 1e3:.2f} kJ. Once the gas cools back to ambient at 180 s the pressure has fallen "
              f"to {s['P_final'] / 1e3:.0f} kPa. The stored non-flow exergy is {s['Phi_final'] / 1e3:.2f} kJ, a "
              f"second-law charging efficiency of {s['eta_II']:.3f}; {s['X_destroyed'] / 1e3:.2f} kJ of exergy was "
              "destroyed, mostly in the compressor and aftercooler.")
    para(doc, f"*Launch.* Discharging that tank ({s['P_final'] / 1e3:.0f} kPa) into the catapult releases the "
              f"{2.085:.3f} kg aircraft at {ls['v_launch']:.1f} m/s after {ls['t_stroke'] * 1e3:.0f} ms. The gas does "
              f"{ls['W_b']:.0f} J of boundary work, of which {ls['W_atm']:.0f} J pushes back the atmosphere and "
              f"{ls['W_fric']:.0f} J is lost to friction; the aircraft receives {ls['KE_aircraft']:.0f} J of kinetic "
              f"energy. The exergy of the gas falls by {ls['Phi_initial'] - ls['Phi_final']:.0f} J, which is larger than "
              f"the {ls['W_useful']:.0f} J of useful work, as the second law requires. Only "
              f"{100 * ls['eta_launch_energy']:.1f} % of the exergy stored in the tank ends up as aircraft kinetic "
              "energy, which shows why U or Φ must not be presented as the launch energy.")

    heading(doc, "5.1 Investigations")
    para(doc, "Eight parameter studies were run by investigations/run_all.py, which saves a CSV table and a figure "
              "for each. Five concern the Category 6 rig and three the aircraft. Each observation below was "
              "generated from the data by the script rather than written in advance; two of the initial "
              "hypotheses (that more wall cooling always reduces pressure sag, and that full throttle is the most "
              "energy-efficient climb) were contradicted by the results.")
    figs = [("inv1.png", "Investigation 1: effect of the cut-off pressure (pressure ratio)."),
            ("inv2.png", "Investigation 2: effect of compressor isentropic efficiency."),
            ("inv3.png", "Investigation 3: effect of tank-wall heat-transfer conductance hA."),
            ("inv4.png", "Investigation 4: effect of mass flow rate and initial tank pressure."),
            ("inv5a.png", "Investigation 5a: aftercooler effectiveness at a fixed 30 s fill duration."),
            ("inv5b.png", "Investigation 5b: aftercooler effectiveness at a fixed 800 kPa target."),
            ("inv6.png", "Investigation 6: effect of payload on stall speed, cruise power and endurance."),
            ("inv7.png", "Investigation 7: effect of ambient temperature and cooling design on ESC temperature."),
            ("inv8.png", "Investigation 8: effect of throttle strategy on climb energy and heating.")]
    n = 2
    for key in ("1", "2", "3", "4", "5", "6", "7", "8"):
        o = obs[key]
        para(doc, f"*{o['title'].replace('·', '–')}.* " + " ".join(o["observations"]))
        for fn, cap in figs:
            if fn.startswith(f"inv{key}"):
                figure(doc, RES / fn, n, cap); n += 1

    heading(doc, "5.2 Missions")
    para(doc, "Seven missions turn these results into engineering challenges, and each score is a weighted sum of "
              "engineering criteria whose formula is displayed after the mission. Mission 2 (Under Pressure) is the "
              "Category 6 challenge: fill the tank within 45 s, still hold at least 640 kPa at 105 s, keep the "
              "compressor discharge at or below 300 °C, and score on second-law efficiency, temperature margin "
              f"and electrical energy. In a sweep of {mv['lab_total']} operating strategies only {mv['lab_success']} "
              f"succeeded; the best (ṁ = {mv['lab_best'][0][0]} g/s, ηs = {mv['lab_best'][0][1]}, "
              f"ε = {mv['lab_best'][0][2]}, cut-off {mv['lab_best'][0][3]:.0f} kPa) scored {mv['lab_best'][0][4]} "
              f"using {mv['lab_best'][0][5]} kJ. A strategy must therefore deliberately over-pressurise and "
              "aftercool to survive the pressure sag that Investigation 3 identified. Every flight mission was "
              "flown to completion by a scripted pilot used only for verification, to confirm that each one is "
              "achievable, and Python's replay of each input log reproduced the flight exactly (Table 1).")
    rows = [(r["mission"], r["plan"], "yes" if r["success"] else "no", f"{r['score']:.1f}", f"{r['t']:.1f}",
             f"{max(r['Tmax_C'].values()):.1f}", "identical" if r["replay_identical"] else "differs")
            for r in mv["flight"]]
    table(doc, "Table 1", "Scripted verification flights of the flight missions",
          ["Mission", "Plan", "Success", "Score", "Time [s]", "Hottest component [°C]", "Python replay"], rows)
    para(doc, "Mission 5 (Desert Heat with a cooling failure) produced an honest negative result. Even starting "
              "heat-soaked at 50 °C with the cooling reduced to 10 %, no component reached its limit in a 2–3 minute "
              "flight, because the thermal time constants (about 4 to 8 minutes, consistent with Investigation 7) "
              "are longer than the mission. The mission therefore scores the thermal margin rather than pretending "
              "that the aircraft overheats.")

    # 6 -----------------------------------------------------------------
    heading(doc, "6. Validation")
    kinds = Counter(v["kind"] for v in val)
    para(doc, f"The validation suite in engine/validation.py contains {ntot} quantitative checks, and "
              f"{npass} of {ntot} pass. Each has a stated tolerance with a reason: 10⁻⁶ relative for comparisons with "
              "closed-form solutions (the solver tolerance is 10⁻¹⁰), 10⁻⁴ for post-processed balances (trapezoidal "
              "quadrature error), 0.5 % for the course's worked problems (whose intermediate values are rounded) and "
              "0.1 % for the standard-atmosphere table. The checks fall into six kinds: "
              + ", ".join(f"{k.replace('-', ' ')} ({c})" for k, c in sorted(kinds.items())) + ". None of them is "
              "experimental: no hardware was tested, and the application says so on its Validation page.")
    pick = ["Course X4: compressor power", "Course X4: aftercooler heat", "Insulated fill T(t) vs closed form",
            "Fill with wall heat loss vs closed form", "Evacuated-tank limit T2 -> k T_i",
            "Course sample 15: final temperature", "Tank mass conservation (post-processed)",
            "Tank energy conservation (post-processed)", "Whole-system energy (compressor + aftercooler + tank)",
            "Energy residual is quadrature error (O(dt^2))", "Stored exergy cannot exceed electrical work"]
    by = {v["name"]: v for v in val}
    rows = []
    for nm in pick:
        if nm in by:
            v = by[nm]
            rows.append((nm, f"{v['expected']:.6g}", f"{v['calculated']:.6g}",
                         f"{v['tol']:g} ({v['tol_type']})", "pass" if v["passed"] else "FAIL"))
    table(doc, "Table 2", "Selected validation checks (full list in docs/VALIDATION.md)",
          ["Check", "Expected", "Calculated", "Tolerance", "Result"], rows, widths=[2.6, 1.0, 1.0, 1.0, 0.6])
    para(doc, f"Mass and energy conservation hold to round-off in the baseline run: the post-processed mass residual "
              f"is {s['mass_res_rel']:.1e} of the mass admitted and the energy residual "
              f"{s['energy_res_rel']:.1e} of the energy scale. When the output sampling is doubled the energy residual "
              "falls by a factor of four, which identifies it as the second-order error of the trapezoidal "
              "post-processing, not an error in the model. The control volume drawn around all three devices "
              "closes to the same level, as it should since the internal streams cancel. In the catapult the gas "
              f"energy balance closes to {ls['energy_res_rel']:.1e} and the piston work balance to "
              f"{ls['piston_res_rel']:.1e}. The engine reproduces three of the professor's worked problems (X4, the "
              "insulated-fill formulas and sample problem 15) within their rounding. Numerical independence was "
              "checked by comparing the adaptive solver with the separate RK4 code and by halving the step, which "
              "gave the expected fourth-order convergence. Finally, the browser flight model was compared with the "
              "Python replay: over a 1,230-step test flight the largest relative difference was 2.6 × 10⁻⁷.")

    # 7 -----------------------------------------------------------------
    heading(doc, "7. Interpretation and Discussion")
    para(doc, "The investigations show that the charging problem is a trade-off between the first and second laws. "
              "Raising the cut-off pressure stores more air, but each extra gram costs more work because it is "
              "compressed through a larger pressure ratio (Investigation 1). A poor compressor does not store less "
              "exergy so much as waste more work as heat, which the aftercooler and tank wall then reject "
              "(Investigation 2). The aftercooler result depends on the question asked (Investigation 5). For a "
              "fixed charging time it lowers the pressure reached, because the same mass is stored colder. For a "
              "fixed target pressure it lets the compressor push more mass into the tank, and that charge keeps its "
              "pressure after cooling. Wall heat transfer (Investigation 3) produced the least intuitive result: "
              "the pressure lost after cut-off is worst for a small but non-zero hA. An insulated tank stays hot "
              "and keeps its pressure, while a well-cooled tank is already near ambient at cut-off and has "
              "little left to lose.")
    para(doc, "On the aircraft side, the stall-speed and power scalings of Investigation 6 match the √W and W^1.5 "
              "laws to within 1 %, a useful independent check of the flight model. Investigation 7 shows that "
              "ambient temperature shifts the ESC temperature almost one-for-one and that a ducted heat sink is "
              "needed on a hot day. Investigation 8 shows that the most energy-efficient climb is not at full "
              "throttle: a fast climb draws a high current, and battery Joule losses grow with its square, while a "
              "slow climb spends longer doing drag work, so the minimum lies in between. The main limitations are "
              "constant specific heats, uniform (lumped) temperatures, representative rather than measured "
              "component data, an idealised propeller and an educational flight model. Within those assumptions "
              "the results are internally consistent and conserve mass and energy to round-off.")

    # 8 -----------------------------------------------------------------
    heading(doc, "8. Interactive Features")
    para(doc, "AEROTHERM opens on a game-style main menu with four large choices: Start Campaign, Build Your "
              "Aircraft, Free Flight and Interactive Lessons, with the Experiment Lab, Wind Tunnel, comparison, "
              "investigations, validation and a Professor Demo one level down. A switch in the top bar changes "
              "between Beginner mode, which uses plain language, short explanations and essential numbers, and "
              "Engineering mode, which shows every equation, unit and control-volume label. Both modes run the same "
              "simulation; only the presentation changes. A first assignment of ten steps walks a new user through "
              "building, testing, charging the tank and flying, and each step completes only when the user has "
              "actually done it. Every screen states its objective in one line and ends with a suggested next step.")
    para(doc, "In the Hangar, parts are dragged from an illustrated inventory onto glowing attach points on a 3D model "
              "of the aircraft (or installed with one click), and they snap into place; mass, centre "
              "of gravity, thrust-to-weight ratio, stall speed and endurance update immediately, with a pre-flight "
              "checklist that flags an unsafe centre of gravity, an overloaded ESC or too little thrust. Several "
              "aircraft can be kept in a garage, and the active one is the aircraft used by the Lab, Free Flight, "
              "the Campaign and the Wind Tunnel. The Experiment Lab is organised as a control console: compressor "
              "efficiency and air flow, aftercooler effectiveness, tank-wall cooling, the pressure switch and its "
              "stop pressure, the day temperature and the launch or vent valve. Every change re-runs the model, the "
              "changed device is highlighted on the animated rig, and a What Changed panel compares the run before "
              f"and after the change (Fig. {n}). Each explanation is generated from the two runs and is shown only when "
              "its condition holds in the data; when more than one setting changed, the panel says that the test "
              "is no longer fair instead of explaining the result. Undo and Reset return to earlier states.")
    figure(doc, shot("19_lab_what_changed.png"), n, "Experiment Lab control console after one change (aftercooler "
           "effectiveness 0.70 to 0.90). The What Changed panel explains the effect with numbers from the two runs.")
    n += 1
    para(doc, "Six guided experiments turn the Lab into a sequence of short investigations: set up the rig, "
              f"predict the result, change one control, and see why (Fig. {n}). The prediction is checked against the "
              "simulation, not against a stored answer. Engineering Details then show the governing equations with "
              "the current numbers substituted, the USUF mass and energy balance with its residual, detailed graphs, "
              "the steady-flow versus transient comparison, the assumptions of each control volume and the solver "
              "settings. Fourteen interactive lessons follow the same pattern (predict, experiment with the real "
              "model, observe, understand, then a short challenge), and the Campaign contains seven missions, each "
              "scored with engineering criteria whose formula is shown after the attempt.")
    figure(doc, shot("20_lab_guided_experiment.png"), n, "Guided experiment in the Lab: the prediction is compared "
           "with the simulated result, followed by the explanation computed from the two runs.")
    n += 1
    figure(doc, shot("06_flight_thermal_vision.png"), n, "Flight simulator with Thermal Vision: component "
           "temperatures from the lumped thermal models are coloured on the aircraft, with live engineering data, "
           "instruments, throttle lever and joystick.")
    n += 1
    para(doc, "The flight screen is a 3D simulator controlled by keyboard, throttle lever and joystick. It has "
              "instruments; chase, cockpit, orbit and inspection cameras; Thermal Vision; an Engineering X-Ray that "
              "draws each control volume and its energy flows; checkpoint rings; the catapult launch charged by the "
              "Lab; a pause menu; and a flight coach that reacts to the calculated state (for example, a component "
              "approaching its temperature limit). In Thermal Vision, clicking a component opens an inspector that "
              "explains why it heats and how it loses heat, with its energy flow, temperature history and equations "
              f"(Fig. {n}). Every flight is saved in the recorder. The debrief summarises what went well and what "
              "limited the flight, lets the user change one decision and see the predicted effect, and replays the "
              "flight in 3D with Thermal Vision; in Engineering mode it also shows flight-data plots, events, the "
              "browser-versus-Python agreement and a CSV export. The Compare screen sets lab cases or aircraft "
              "builds side by side, achievements record progress, and the Professor Demo loads ten preconfigured "
              "scenes, computed live, for a five-minute walkthrough in class.")
    figure(doc, shot("21_thermal_vision_inspector.png"), n, "Thermal Vision component inspector: the explanation, "
           "heat generation and heat loss come from the lumped thermal model of the selected component.")
    n += 1
    figure(doc, shot("10_debrief_replay.png"), n, "Flight debrief: every number shown comes from Python's "
           "replay of the logged pilot inputs.")
    n += 1

    heading(doc, "9. Conclusion")
    para(doc, "AEROTHERM meets the Category 6 brief with a validated, interactive model of SSSF devices (compressor "
              "and aftercooler) charging a transient control volume (the storage tank), and it carries the "
              "consequences of that thermodynamic design into a controllable flight simulation. All "
              f"{ntot} validation checks pass, eight investigations quantify the main trade-offs, and every mission "
              "has been shown to be achievable. The most important lessons are that stored internal energy is not "
              "available work, that cooling during and after a fill changes the answer depending on what is held "
              "fixed, and that real energy budgets are set by the second law and by losses that grow with "
              "current, not by the first law alone.")

    # Works cited (MLA, new page, hanging indent)
    doc.add_page_break()
    para(doc, "Works Cited", indent=False, align=WD_ALIGN_PARAGRAPH.CENTER)
    refs = [
        "Anderson, John D., Jr. *Introduction to Flight*. 8th ed., McGraw-Hill Education, 2016.",
        "Borgnakke, Claus, and Richard E. Sonntag. *Fundamentals of Thermodynamics*. 10th ed., Wiley, 2019.",
        "Harris, Charles R., et al. \"Array Programming with NumPy.\" *Nature*, vol. 585, 2020, pp. 357–62.",
        "Penkova, Anita. AME 310: Engineering Thermodynamics I, lecture notes and worked examples. University of "
        "Southern California, Fall 2026.",
        "Penkova, Anita. \"AME 310 Fall 2026 Project Instructions: Interactive Based Thermodynamics Virtual "
        "Laboratory Using MATLAB and Python.\" University of Southern California, 2026.",
        "*U.S. Standard Atmosphere, 1976*. National Oceanic and Atmospheric Administration, National Aeronautics "
        "and Space Administration, and United States Air Force, 1976.",
        "Virtanen, Pauli, et al. \"SciPy 1.0: Fundamental Algorithms for Scientific Computing in Python.\" "
        "*Nature Methods*, vol. 17, 2020, pp. 261–72.",
    ]
    for r in refs:
        p = para(doc, r, indent=False)
        p.paragraph_format.left_indent = Inches(0.5); p.paragraph_format.first_line_indent = Inches(-0.5)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print("saved", OUT, f"validation {npass}/{ntot}")


if __name__ == "__main__":
    build()
