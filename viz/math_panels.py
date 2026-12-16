"""
SHOW ME THE MATH — homework-style solution panels with LIVE numerical substitution.

Structure follows the AME 310 problem-solving method found in the course materials
(Quiz 4 cheat sheet "How to solve every problem" + final cheat sheet):
  1 Problem statement  2 System sketch / CV  3 Knowns  4 Unknowns  5 Assumptions (and why each term drops)
  6 Mass balance  7 Energy equation, cross out zero terms  8 Numerical substitution  9 Units
  10 Boxed answer with sign (W out +, W in -, Q in +, Q out -)  11 Physical interpretation
Notation: Borgnakke & Sonntag / AME 310 (i = inlet, e = exit, states 1, 2, 3; Q > 0 into the system,
W > 0 out of the system).  Course working units are kPa, kJ, kW; the engine computes in SI base units.
"""
from __future__ import annotations

import math

import streamlit as st

from engine.constants import CP_AIR, CV_AIR, R_AIR, K_AIR

K0 = 273.15


def _list(items):
    return "\n".join(f"- {x}" for x in items)


def solution(title: str, statement: str, knowns: list, unknowns: list, assumptions: list, steps: list,
             answer: str, interpretation: str, cv: str = "", neglect: str = "", key: str = "", tryit=None):
    """
    steps: list of (heading, latex_or_None, explanation)
    tryit: optional callable rendering an interactive mini-calculator inside the panel.
    """
    from viz import ui
    with st.expander(f"SHOW ME THE MATH — {title}", expanded=ui.math_on()):
        st.markdown(f"**1 · Problem statement.** {statement}")
        if cv:
            st.markdown(f"**2 · System / control volume.** {cv}")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**3 · Known (live values)**")
            st.markdown(_list([f"${s}$ = {v} {u}" for s, v, u in knowns]))
        with c2:
            st.markdown("**4 · Find**")
            st.markdown(_list(unknowns))
        st.markdown("**5 · Assumptions** (write these first, as in the course method)")
        st.markdown(_list(assumptions))
        n = 6
        for head, latex, expl in steps:
            st.markdown(f"**{n} · {head}.** {expl}")
            if latex:
                st.latex(latex)
            n += 1
        st.markdown(f"**{n} · Answer (with sign and units)**")
        st.latex(r"\boxed{" + answer + "}")
        st.markdown(f"**{n + 1} · Physical interpretation.** {interpretation}")
        if neglect:
            st.caption("When can a term be neglected? " + neglect)
        if tryit:
            st.markdown("**Try it — change a variable and watch the solution respond:**")
            tryit()


# ------------------------------------------------------------------------------------------------
# Category 6 devices
# ------------------------------------------------------------------------------------------------
def compressor_math(P1, T1, P2, m_dot, eta, key="cm"):
    k = K_AIR
    r = max(P2 / P1, 1.0)
    T2s = T1 * r ** ((k - 1) / k)
    T2 = T1 + (T2s - T1) / eta
    w = CP_AIR * (T1 - T2)
    W = m_dot * w

    def tryit():
        c1, c2 = st.columns(2)
        e2 = c1.slider("η_s (try)", 0.40, 1.00, float(eta), 0.01, key=key + "_e")
        r2 = c2.slider("Pressure ratio r (try)", 1.0, 15.0, float(round(r, 1)), 0.1, key=key + "_r")
        T2b = T1 + (T1 * r2 ** ((k - 1) / k) - T1) / e2
        st.latex(rf"T_2 = {T1:.1f} + \frac{{{T1:.1f}\,({r2:.2f})^{{0.2857}} - {T1:.1f}}}{{{e2:.2f}}} = {T2b:.1f}\ \text{{K}}"
                 rf"\quad\Rightarrow\quad w = C_p(T_1 - T_2) = {CP_AIR * (T1 - T2b) / 1000:.2f}\ \text{{kJ/kg}}")
        st.caption("Higher r or lower η_s → hotter exit air and more (negative) work. Prediction check: did you expect that?")

    solution(
        "Compressor (SSSF)", "Air is compressed steadily from state 1 to the tank pressure. Find the exit temperature and the power.",
        knowns=[("P_1", f"{P1 / 1e3:.1f}", "kPa"), ("T_1", f"{T1:.2f}", "K"), ("P_2", f"{P2 / 1e3:.1f}", "kPa (= tank + line drop)"),
                ("\\dot m", f"{m_dot * 1e3:.3f}", "g/s"), ("\\eta_s", f"{eta:.2f}", ""), ("C_p,\\,k", "1.004 kJ/kg·K, 1.400", "(Table A.5)")],
        unknowns=["$T_2$ (exit temperature)", "$\\dot W$ (power, course sign)"],
        cv="Dashed cyan CV around the compressor casing: one inlet (1), one exit (2).",
        assumptions=["SSSF: $\\dot m_i = \\dot m_e = \\dot m$, $(dE/dt)_{cv} = 0$ — the device itself stores nothing",
                     "Adiabatic, $\\dot Q = 0$ — gas passes through too fast for significant heat loss",
                     "$\\Delta KE = \\Delta PE = 0$ — no velocities or heights given",
                     "Ideal gas, constant specific heats (Table A.5)",
                     "Quasi-steady: $P_2(t)$ follows the tank, evaluated at each instant",
                     "Isentropic efficiency $\\eta_s$ — *extension beyond AME 310 (Borgnakke Ch. 7)*"],
        steps=[("Mass balance", r"\dot m_1 = \dot m_2 = \dot m", "One inlet, one exit, steady."),
               ("Energy equation (cross out zero terms)",
                r"\cancel{\frac{dE_{cv}}{dt}} = \cancel{\dot Q} - \dot W + \dot m\left(h_1 + \cancel{\tfrac{V_1^2}{2}} + \cancel{gz_1}\right) - \dot m\left(h_2 + \cancel{\tfrac{V_2^2}{2}} + \cancel{gz_2}\right)"
                r"\;\Rightarrow\; \dot W = \dot m (h_1 - h_2) = \dot m C_p (T_1 - T_2)",
                "Only the enthalpy change remains."),
               ("Exit temperature (device model)",
                rf"T_{{2s}} = T_1 r^{{(k-1)/k}} = {T1:.2f}\,({r:.3f})^{{0.2857}} = {T2s:.2f}\ \text{{K}},\quad T_2 = T_1 + \frac{{T_{{2s}} - T_1}}{{\eta_s}} = {T2:.2f}\ \text{{K}}",
                "η_s compares the ideal (reversible) work with the actual work."),
               ("Numerical substitution",
                rf"\dot W = ({m_dot:.4g}\ \text{{kg/s}})(1.004\ \text{{kJ/kg·K}})({T1:.2f} - {T2:.2f})\ \text{{K}} = {W / 1e3:.4f}\ \text{{kW}}",
                "Units: kg/s × kJ/(kg·K) × K = kJ/s = kW.")],
        answer=rf"T_2 = {T2:.1f}\ \text{{K}}\ ({T2 - K0:.1f}^\circ\text{{C}}),\qquad \dot W = {W:.1f}\ \text{{W}}\ \ (\text{{work IN}})",
        interpretation=("The negative sign means work is done ON the air. That work raises the air's enthalpy, which is why the "
                        "compressed air is hot. As the tank pressure rises, r rises, so every additional gram costs more work and "
                        "leaves the compressor hotter."),
        neglect="ΔKE is negligible unless velocities exceed ~45 m/s (1 kJ/kg); heat loss is small because the residence time is short.",
        key=key, tryit=tryit)


def aftercooler_math(T2, T_amb, m_dot, eps, key="am"):
    T3 = T2 - eps * (T2 - T_amb)
    Q = m_dot * CP_AIR * (T3 - T2)
    solution("Aftercooler (SSSF heat exchanger)", "Hot air from the compressor is cooled toward ambient before entering the tank.",
             knowns=[("T_2", f"{T2:.2f}", "K"), ("T_{amb}", f"{T_amb:.2f}", "K"), ("\\dot m", f"{m_dot * 1e3:.3f}", "g/s"), ("\\varepsilon", f"{eps:.2f}", "")],
             unknowns=["$T_3$", "$\\dot Q$"],
             cv="Dashed cyan CV around the air side of the cooler (inlet 2, exit 3).",
             assumptions=["SSSF, one stream", "$\\dot W = 0$ (no shaft)", "$\\Delta KE = \\Delta PE = 0$, $P_3 = P_2$",
                          "Effectiveness model $T_3 = T_2 - \\varepsilon (T_2 - T_{amb})$"],
             steps=[("Energy equation", r"\dot Q - \cancel{\dot W} = \dot m (h_3 - h_2) = \dot m C_p (T_3 - T_2)", "No work, so heat equals the enthalpy change."),
                    ("Exit temperature", rf"T_3 = {T2:.2f} - {eps:.2f}({T2:.2f} - {T_amb:.2f}) = {T3:.2f}\ \text{{K}}", ""),
                    ("Substitution", rf"\dot Q = ({m_dot:.4g})(1.004)({T3:.2f} - {T2:.2f}) = {Q / 1e3:.4f}\ \text{{kW}}", "")],
             answer=rf"T_3 = {T3:.1f}\ \text{{K}},\quad \dot Q = {Q:.1f}\ \text{{W}}\ \ (\text{{heat OUT}})",
             interpretation="Removing heat before storage means less internal energy enters the tank, so the tank is cooler and "
                            "loses less pressure when it later cools to ambient (the 'pressure sag').", key=key)


def tank_math(res, i, cfg, key="tm"):
    d = res.data
    m, T, P = d["m"][i], d["T"][i], d["P"][i]
    mi, me, T3, Qw = d["m_in"][i], d["m_out"][i], d["T3"][i], d["Q_wall"][i] + d["Q_ext"][i]
    dU = Qw + mi * CP_AIR * T3 - me * CP_AIR * T
    dTdt = (Qw + mi * (CP_AIR * T3 - CV_AIR * T) - me * R_AIR * T) / (m * CV_AIR)
    s = res.summary
    solution("Storage tank (transient, uniform state)", f"Evaluate the tank's mass and energy balances at t = {d['t'][i]:.1f} s.",
             knowns=[("V", f"{cfg.V_tank * 1000:.2f}", "L"), ("m", f"{m * 1000:.3f}", "g"), ("T", f"{T:.2f}", "K"),
                     ("\\dot m_i", f"{mi * 1000:.4f}", "g/s"), ("T_3\\ (\\text{line})", f"{T3:.2f}", "K"),
                     ("\\dot m_e", f"{me * 1000:.4f}", "g/s"), ("\\dot Q", f"{Qw:.3f}", "W")],
             unknowns=["$dm/dt$, $dU/dt$, $dT/dt$", "$P$", "Integrated USUF balance from 0 to $t$"],
             cv="Solid amber CV around the rigid tank — mass and energy accumulate (NOT steady).",
             assumptions=["Uniform state inside the tank at each instant (well mixed)", "Rigid: $W_b = 0$, no shaft work",
                          "Inlet h is the LINE state ($h_i = C_p T_3$); exit h is the TANK state ($h_e = C_p T$)",
                          "$\\Delta KE = \\Delta PE = 0$; ideal gas with constant $C_p, C_v$",
                          "$\\dot Q = -hA(T - T_{amb}) + \\dot Q_{ext}$"],
             steps=[("Mass rate balance", rf"\frac{{dm}}{{dt}} = \dot m_i - \dot m_e = {mi * 1000:.4f} - {me * 1000:.4f} = {(mi - me) * 1000:.4f}\ \text{{g/s}}", ""),
                    ("Energy rate balance (cross out zero terms)",
                     r"\frac{dU}{dt} = \dot Q - \cancel{\dot W} + \dot m_i h_i - \dot m_e h_e", "Flow carries enthalpy; the tank stores internal energy."),
                    ("Substitution", rf"\frac{{dU}}{{dt}} = {Qw:.2f} + ({mi:.3e})(1004)({T3:.2f}) - ({me:.3e})(1004)({T:.2f}) = {dU:.2f}\ \text{{W}}", ""),
                    ("Temperature rate (U = m C_v T)", rf"m C_v \frac{{dT}}{{dt}} = \dot Q + \dot m_i (C_p T_3 - C_v T) - \dot m_e R T \Rightarrow \frac{{dT}}{{dt}} = {dTdt:.4f}\ \text{{K/s}}", ""),
                    ("Pressure (ideal gas)", rf"P = \frac{{mRT}}{{V}} = \frac{{({m:.4e})(0.287)({T:.2f})}}{{{cfg.V_tank}}} = {P / 1e3:.2f}\ \text{{kPa}}", ""),
                    ("Integrated (USUF) form, 0 → t — course equation",
                     rf"m_2u_2 - m_1u_1 = Q - W + m_i h_i - m_e h_e:\quad {(d['U'][i] - d['U'][0]) / 1e3:.4f} \approx "
                     rf"{(d['cum_Q_wall'][i] + d['cum_Q_ext'][i]) / 1e3:.4f} + {d['cum_H_in'][i] / 1e3:.4f} - {d['cum_H_out'][i] / 1e3:.4f}\ \text{{kJ}}",
                     f"Residual = {d['energy_res'][i]:.3e} J (trapezoid integration of the saved flows).")],
             answer=rf"P = {P / 1e3:.1f}\ \text{{kPa}},\ \ T = {T - K0:.1f}^\circ\text{{C}},\ \ \frac{{dT}}{{dt}} = {dTdt:.3f}\ \text{{K/s}}",
             interpretation=("While filling, entering air pushes its flow work (Pv) into the tank, so the stored internal energy "
                             "rises faster than C_v T_i per kg — the tank heats above the line temperature. Once the compressor stops "
                             "the tank becomes a control mass and cools toward ambient, and P falls in proportion to T."), key=key)


def lumped_math(name, mc, Q_gen, hA, T, T_amb, extra_latex="", key="lm"):
    T_inf = T_amb + Q_gen / hA if hA > 0 else float("inf")
    tau = mc / hA if hA > 0 else float("inf")
    dTdt = (Q_gen - hA * (T - T_amb)) / mc
    solution(f"{name} temperature (lumped control mass)", f"Predict how the {name.lower()} temperature evolves.",
             knowns=[("mc", f"{mc:.1f}", "J/K"), ("\\dot Q_{gen}", f"{Q_gen:.3f}", "W"), ("hA", f"{hA:.4f}", "W/K"),
                     ("T", f"{T - K0:.2f}", "°C"), ("T_\\infty", f"{T_amb - K0:.2f}", "°C")],
             unknowns=["$dT/dt$", "Steady temperature $T_{ss}$", "Time constant $\\tau$"],
             cv="Control mass = the component (one uniform temperature).",
             assumptions=["Lumped (uniform) temperature — no internal gradients", "Constant m c", "Convection $\\dot Q_{out} = hA(T - T_\\infty)$",
                          "Same ODE form as the course's well-stirred tank: $mc\\,dT/dt = \\dot Q - \\dot W + \\dot m c(T_i - T)$"],
             steps=[("First law, rate form", r"mc\frac{dT}{dt} = \dot Q_{gen} - hA(T - T_\infty)", extra_latex),
                    ("Substitution", rf"{mc:.1f}\frac{{dT}}{{dt}} = {Q_gen:.3f} - {hA:.4f}({T - K0:.2f} - {T_amb - K0:.2f}) \Rightarrow \frac{{dT}}{{dt}} = {dTdt * 60:.3f}\ \text{{K/min}}", ""),
                    ("Steady value and solution (separate variables)",
                     rf"T_{{ss}} = T_\infty + \frac{{\dot Q_{{gen}}}}{{hA}} = {T_inf - K0:.1f}^\circ\text{{C}},\quad \tau = \frac{{mc}}{{hA}} = {tau:.0f}\ \text{{s}},\quad T(t) = T_{{ss}} + (T_0 - T_{{ss}})e^{{-t/\tau}}", "")],
             answer=rf"\frac{{dT}}{{dt}} = {dTdt * 60:.2f}\ \text{{K/min}},\quad T_{{ss}} = {T_inf - K0:.1f}^\circ\text{{C}},\quad \tau = {tau:.0f}\ \text{{s}}",
             interpretation=("Temperature rises while generation exceeds convective rejection. A larger hA (cooling airflow) lowers "
                             "the steady temperature AND shortens the time constant; a larger heat capacity mc only slows the approach."),
             key=key)
