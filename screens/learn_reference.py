"""COURSE REFERENCE (Engineering Center): AME 310 concepts used in AEROTHERM, worked course examples reproduced live by the
engine, quick prediction questions and the glossary.  (The interactive lessons are on screens/learn.py.)"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from engine import analytic as an
from engine.compressor import compressor
from engine.heat_exchanger import aftercooler, cooling_water_flow
from engine.tank_system import FillConfig, simulate_fill
from viz.format import badges, K0
from viz.plots import line, config as pcfg
from viz import ui

ss = st.session_state
ui.page_header("Course Reference", "Methods, worked examples and a glossary in the AME 310 notation (Borgnakke & "
               "Sonntag). The interactive lessons are in Lessons.")
st.markdown(badges("course") + "&nbsp; Notation and sign convention follow the AME 310 course text (Borgnakke & Sonntag): "
            "states 1, 2, 3; inlet *i*, exit *e*; **Q > 0 into the system, W > 0 out of the system** (so a compressor has Ẇ < 0). "
            "Air is an ideal gas with constant specific heats from Table A.5: R = 0.287, C_p = 1.004, C_v = 0.717 kJ/kg·K, k = 1.40.",
            unsafe_allow_html=True)

mods = ["1 · Method & sign convention", "2 · SSSF devices (compressor, aftercooler, valves)", "3 · Transient tank (USUF)",
        "4 · Lumped heating & the well-stirred tank", "5 · Aircraft energy chain & propeller CV", "6 · Predict-then-test",
        "7 · Glossary"]
m = st.radio("Module", mods, horizontal=True)

if m == mods[0]:
    st.markdown("""
### The six-step method used everywhere in AEROTHERM
1. **Draw & label** the system or control volume (CV), the states and every mass, heat and work interaction.
2. **State assumptions** (steady or transient, adiabatic, ΔKE ≈ 0, ΔPE ≈ 0, ideal gas, constant specific heats…).
3. **Conservation of mass.**
4. **Conservation of energy**: write the general form, then **cross out** the terms the assumptions remove.
5. **Properties** (ideal-gas relations, Table A.5).
6. **Solve**, box the answer **with its sign and units**, and interpret it.
""")
    st.latex(r"\text{SSSF:}\quad \dot Q_{CV} + \sum \dot m_i\left(h_i + \tfrac{V_i^2}{2} + gz_i\right) = \dot W_{CV} + \sum \dot m_e\left(h_e + \tfrac{V_e^2}{2} + gz_e\right)")
    st.latex(r"\text{USUF:}\quad m_2u_2 - m_1u_1 = {}_1Q_2 - {}_1W_2 + \sum m_i h_i - \sum m_e h_e")
    st.markdown("**Sign convention check:** a compressor needs work input, so Ẇ < 0; an aftercooler loses heat to the water, so "
                "Q̇ < 0 for the air. AEROTHERM reports every device with this convention (see the Lab energy table).")

elif m == mods[1]:
    st.markdown("### Course problem X4: compressor + aftercooler, reproduced by the engine")
    X = an.COURSE_X4
    c = compressor(X["P1"] * 1e3, X["T1"], X["P2"] * 1e3, X["m_dot"], model="prescribed", T2_prescribed=X["T2"])
    a = aftercooler(X["T2"], X["T1"], X["m_dot"], eps=(X["T2"] - X["T3"]) / (X["T2"] - X["T1"]))
    mw = cooling_water_flow(a.Q_dot, X["dT_water"])
    st.markdown(f"Given ṁ = {X['m_dot']} kg/s, {X['P1']:.0f} → {X['P2']:.0f} kPa, T₁ = {X['T1']:.0f} K, T₂ = {X['T2']:.0f} K, "
                f"aftercooler exit T₃ = {X['T3']:.0f} K, cooling water ΔT = {X['dT_water']:.0f} °C.")
    st.latex(rf"\dot W_{{comp}} = \dot m C_p (T_1 - T_2) = {X['m_dot']}(1.004)({X['T1']:.0f} - {X['T2']:.0f}) = \boxed{{{c.W_dot / 1e3:.1f}\ \text{{kW}}}}\quad(\text{{course: }}{X['W_dot_kW']}\ \text{{kW}})")
    st.latex(rf"\dot Q_{{ac}} = \dot m C_p (T_3 - T_2) = \boxed{{{a.Q_dot / 1e3:.1f}\ \text{{kW}}}}\quad(\text{{course: }}{X['Q_dot_kW']}\ \text{{kW}})")
    st.latex(rf"\dot m_w = \frac{{-\dot Q_{{ac}}}}{{c_w \Delta T_w}} = \boxed{{{mw:.2f}\ \text{{kg/s}}}}\quad(\text{{course: }}{X['m_water']}\ \text{{kg/s}})")
    st.markdown("### Throttling valve vs. nozzle / orifice (two different CVs)")
    st.markdown("- **Throttle (isenthalpic):** SSSF, adiabatic, no work, ΔKE ≈ 0 ⇒ h_e = h_i ⇒ for an ideal gas T_e = T_i. "
                "Pressure drops but temperature does not (ideal gas); entropy is generated.\n"
                "- **Nozzle / launch-valve orifice:** SSSF, adiabatic, no work, but **KE is NOT negligible**: "
                "h_i = h_e + V_e²/2. The gas accelerates and cools at the throat; the flow chokes when P_down/P_up < 0.528 "
                "(k = 1.4). AEROTHERM uses this model for the catapult valve and the tank vent.")
    st.markdown("**Beyond AME 310:** isentropic efficiency, entropy generation and exergy (Borgnakke Ch. 7–8) are shown in the "
                "Lab as labelled extensions; the core analysis uses the First Law only.")

elif m == mods[2]:
    st.markdown("### Filling a rigid tank: cheat-sheet relations checked against the full simulation")
    st.latex(r"\text{Insulated, evacuated: } u_2 = h_i \Rightarrow T_2 = kT_i \qquad \text{Insulated, initially at } P_1: \; T_2 = \frac{kT_iP_2}{P_2 + P_1\left(\frac{kT_i}{T_1} - 1\right)}")
    P1, T1, Ti = 100e3, 298.15, 298.15
    P2 = st.slider("Final pressure P₂ [kPa]", 150, 1000, 600, 50) * 1e3
    T2_cs = an.insulated_fill_T2_from_P2(P2, P1, T1, Ti)
    mi = an.mass_admitted_insulated(P1, P2, 0.005, Ti)
    from engine.analytic import fill_constant_inlet
    t = np.linspace(0, mi / 1e-3, 200)
    m_, T_ = fill_constant_inlet(t, P1 * 0.005 / (287.0 * T1), T1, 1e-3, Ti)
    st.markdown(f"Cheat sheet: **T₂ = {T2_cs - K0:.1f} °C**, admitted mass **m_i = {mi * 1e3:.2f} g**. "
                f"The closed-form solution of the tank ODE m c_v dT/dt = ṁ(c_p T_i − c_v T) (separation of variables, independent of the "
                f"cheat-sheet algebra) for the same admitted mass gives **T₂ = {T_[-1] - K0:.1f} °C** (difference {abs(T_[-1] - T2_cs):.2e} K). "
                "The full transient simulation is checked against the same solution on the Validation page.")
    st.markdown("### Course final sample 15 (variable inlet temperature, heat loss), reproduced")
    S = an.COURSE_SAMPLE15
    st.markdown(f"1 m³ tank from {S['P1']:.0f} kPa, {S['T1']:.0f} K to {S['P2']:.0f} kPa, {S['T2']:.0f} K with inlet T = 300 + 40a "
                f"and Q = {S['Q_fill']:.0f} kJ. The engine's generic tank solver reproduces the worked solution; see the "
                "Validation page (category 'Course examples') for each number and its tolerance.")

elif m == mods[3]:
    st.markdown("### The same ODE, three places: well-stirred tank, aircraft components, Category 6 tank wall")
    st.latex(r"m c \frac{dT}{dt} = \dot Q - \dot W + \dot m c (T_i - T) \;\Rightarrow\; T(t) = T_\infty + (T_0 - T_\infty)e^{-t/\tau}")
    E = an.COURSE_STIRRED_TANK
    tau = E["tau_s"]
    tt = np.linspace(0, 3600, 200)
    T_course = an.lumped_step_response(tt, E["T1"], E["T_inf"], tau)
    fig = line(tt / 60, {"Lumped solution (engine)": T_course}, "Course Ex. 5: well-stirred tank (45 kg water)", "t [min]", "T [°C]", height=330)
    fig.add_scatter(x=[a / 60 for a, _ in E["table"]], y=[b for _, b in E["table"]], mode="markers", name="Course table",
                    marker=dict(size=10, color="#ffb020"))
    st.plotly_chart(fig, config=pcfg(), width="stretch")
    st.markdown(f"T∞ = {E['T_inf']} °C and τ = mc/(ṁc) = {tau:.0f} s from the course solution. AEROTHERM's battery, ESC and motor use "
                "exactly this form with Q̇ = heat generated and hA(T − T∞) in place of the flow term; Thermal Vision colours are "
                "this temperature.")

elif m == mods[4]:
    st.markdown("### Energy chain of the electric aircraft (each box is a CV)")
    st.latex(r"P_{chem} = V_{oc}I \;\to\; \underbrace{I^2R}_{\dot Q_{batt}} \;\to\; P_{term} = V_tI \;\to\; \underbrace{(1-\eta_{ESC})P_{term}}_{\dot Q_{ESC}} \;\to\; \underbrace{(1-\eta_m)P_{in}}_{\dot Q_{motor}} \;\to\; P_{shaft}")
    st.markdown("**Propeller as an SSSF control volume** (inlet far upstream at V∞, exit in the slipstream at V_e; "
                "adiabatic, Δh ≈ 0, ΔPE ≈ 0 — the KE term is the whole story):")
    st.latex(r"-\dot W_{shaft} = \dot m\left(\frac{V_e^2}{2} - \frac{V_\infty^2}{2}\right),\qquad T = \dot m (V_e - V_\infty),\qquad \eta_{ideal} = \frac{TV_\infty}{\dot W_{shaft}} = \frac{2}{1 + V_e/V_\infty}")
    st.markdown("The shaft work that does not become thrust work stays as kinetic energy in the slipstream (and profile losses). "
                "A bigger disk moves more air more slowly, which wastes less KE: that is why the 15-inch propeller has the best "
                "static thrust per watt.")

elif m == mods[5]:
    st.markdown("### Predict, then test with the real model")
    q = st.radio("Q1. Tank charged to 800 kPa with an aftercooler (ε = 0.9) vs. without (ε = 0). Which takes LONGER to reach 800 kPa?",
                 ["Without aftercooler", "With aftercooler", "Same time"], index=None)
    if q:
        a0 = simulate_fill(FillConfig(eps_ac=0.0, n_out=300)).summary["t_cutoff"]
        a1 = simulate_fill(FillConfig(eps_ac=0.9, n_out=300)).summary["t_cutoff"]
        right = "With aftercooler" if a1 > a0 else "Without aftercooler"
        st.markdown(f"{'✅ Correct' if q == right else '❌ Not quite'}. Model: ε = 0 → {a0:.1f} s, ε = 0.9 → {a1:.1f} s. "
                    "Cooler air is denser, so more mass (and time) is needed to reach the same pressure, but that air keeps its "
                    "pressure after cut-off.")
    q2 = st.radio("Q2. A rigid sealed tank at 800 kPa and 150 °C cools to 25 °C. The final pressure is about…",
                  ["800 kPa", "≈ 563 kPa", "≈ 133 kPa"], index=None)
    if q2:
        Pf = 800 * (298.15 / 423.15)
        st.markdown(f"{'✅ Correct' if q2.startswith('≈ 563') else '❌ Not quite'}. Constant m and V: P₂/P₁ = T₂/T₁ ⇒ "
                    f"P₂ = 800 × 298.15/423.15 = **{Pf:.0f} kPa** (absolute temperatures!).")
    q3 = st.radio("Q3. Doubling the payload mass of a cruising aircraft multiplies the power required by about…",
                  ["1.4", "2", "2.8"], index=None)
    if q3:
        st.markdown(f"{'✅ Correct' if q3 == '2.8' else '❌ Not quite'}. At the same C_L, V ∝ √W and D ∝ W, so P = DV ∝ W^1.5 = 2^1.5 ≈ 2.83. "
                    "Investigation 6 checks this with the full model.")

else:
    rows = [("SSSF", "Steady-state steady-flow: CV properties do not change with time; ṁ_in = ṁ_out."),
            ("USUF / transient", "Uniform-state uniform-flow: CV state changes with time but is uniform at each instant."),
            ("Control volume (CV)", "Region of space that mass can cross; open system."),
            ("Control mass", "Fixed quantity of matter; closed system (e.g. sealed tank, battery as a lumped body)."),
            ("Isentropic efficiency η_s", "Ideal (isentropic) work ÷ actual work for a compressor (Beyond AME 310)."),
            ("Aftercooler effectiveness ε", "(T₂ − T₃)/(T₂ − T_coolant): fraction of the maximum possible cooling achieved."),
            ("Choked flow", "Orifice flow that cannot increase further as downstream pressure falls (Mach 1 at the throat)."),
            ("Exergy Φ / ψ", "Maximum useful work obtainable relative to the surroundings; Φ for a stored mass, ψ for a flowing stream."),
            ("Lumped model", "Uniform temperature body: m c dT/dt = Q̇_gen − hA(T − T∞)."),
            ("Time constant τ", "mc/hA: time to cover 63 % of the way to the steady temperature."),
            ("Static margin", "Distance from the CG to the neutral point as a fraction of chord; positive = stable."),
            ("SOC", "Battery state of charge (fraction of capacity remaining).")]
    st.dataframe(pd.DataFrame(rows, columns=["Term", "Meaning"]), hide_index=True, width="stretch")
