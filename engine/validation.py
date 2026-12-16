"""
ENGINEERING VALIDATION SUITE.

Every check returns a row:
    name, category, relation (governing relationship), expected, calculated, abs_err, rel_err,
    tol (and tol_type), passed, explanation, kind
kind distinguishes:
    "verification-analytic"  : numerical model vs an independently derived closed-form solution
    "verification-course"    : numerical model vs a worked AME 310 problem (professor's solution values)
    "verification-reference" : vs published reference data (U.S. Standard Atmosphere 1976)
    "conservation"           : post-processed mass / energy balance residuals
    "numerical"              : solver convergence and solver-setting independence
    "physical-consistency"   : second-law and limit checks
None of these is EXPERIMENTAL validation (comparison with measured hardware data); that distinction is
stated on the Validation page and in the report.

TOLERANCE POLICY (explained on the Validation page):
  * analytic comparisons of the ODE solution: rel 1e-6 (solver rtol is 1e-10; the remainder is
    output interpolation and the rounded Table A.5 constants)
  * post-processed balances: rel 1e-4 — the trapezoid rule on ~1200 samples has O(dt^2) error;
    a separate check shows the residual falls ~4x when the sampling is doubled (quadrature, not model error)
  * course worked problems: rel 0.5 % — the professor's solutions round intermediate values to 3-4 digits
  * ISA table: rel 0.1 % — table values are printed to 4-5 significant figures
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np

from .constants import CP_AIR, CV_AIR, R_AIR, K_AIR
from . import analytic as an
from .compressor import compressor
from .heat_exchanger import aftercooler, cooling_water_flow
from .tank_system import FillConfig, simulate_fill, rk4_fill
from .tank_generic import fill_generic
from .launcher import LaunchConfig, simulate_launch
from .atmosphere import isa
from .electric import drivetrain, lumped_euler
from .propeller import prop_state


def _row(name, category, relation, expected, calculated, tol, explanation, kind, tol_type="rel", passed=None, units=""):
    expected = float(expected); calculated = float(calculated)
    abs_err = abs(calculated - expected)
    rel_err = abs_err / abs(expected) if expected != 0 else float("nan")
    if passed is None:
        passed = (rel_err <= tol) if tol_type == "rel" else (abs_err <= tol)
    return dict(name=name, category=category, relation=relation, expected=expected, calculated=calculated,
                abs_err=abs_err, rel_err=rel_err, tol=tol, tol_type=tol_type, passed=bool(passed),
                explanation=explanation, kind=kind, units=units)


# =============================================================================================
# CATEGORY 6: compressor + aftercooler + tank
# =============================================================================================
def check_course_X4():
    c = compressor(100e3, 300.0, 600e3, 0.5, model="prescribed", T2_prescribed=500.0)
    a = aftercooler(500.0, 300.0, 0.5, eps=(500 - 310) / (500 - 300))
    mw = cooling_water_flow(a.Q_dot, 10.0)
    ref = an.COURSE_X4
    return [
        _row("Course X4: compressor power", "Category 6 — SSSF devices", r"\dot W = \dot m\,C_p (T_1 - T_2)",
             ref["W_dot_kW"] * 1e3, c.W_dot, 5e-3, "AME 310 practice problem X4 (compressor + aftercooler). "
             "Negative sign = work IN, matching the course convention.", "verification-course", units="W"),
        _row("Course X4: aftercooler heat", "Category 6 — SSSF devices", r"\dot Q = \dot m\,C_p (T_3 - T_2)",
             ref["Q_dot_kW"] * 1e3, a.Q_dot, 5e-3, "Heat removed from the air (negative, out of the CV).",
             "verification-course", units="W"),
        _row("Course X4: cooling-water flow", "Category 6 — SSSF devices", r"\dot m_w = -\dot Q/(c_w \Delta T_w)",
             ref["m_water"], mw, 5e-3, "Water absorbs the heat the air loses (big-CV check).", "verification-course",
             units="kg/s"),
    ]


def check_compressor_ideal():
    # Hand calculation with k = Cp/Cv = 1.004/0.717 (Table A.5).  (Using the rounded printed k = 1.400 gives
    # 543.43 K instead — a 0.03 % difference that comes purely from rounding in the table.)
    k_tab = 1.004 / 0.717
    T2s_hand = 300.0 * 8.0 ** ((k_tab - 1.0) / k_tab)
    c = compressor(100e3, 300.0, 800e3, 1.0, model="isentropic", eta_s=1.0)
    c2 = compressor(100e3, 300.0, 800e3, 1.0, model="isentropic", eta_s=0.8)
    return [
        _row("Ideal compressor exit temperature", "Category 6 — SSSF devices",
             r"T_{2s} = T_1 (P_2/P_1)^{(k-1)/k}", T2s_hand, c.T2, 1e-12,
             "eta_s = 1 limit vs a hand calculation with k = Cp/Cv = 1.40028. The rounded k = 1.400 printed in "
             "Table A.5 would give 543.43 K (0.03 % lower) — a table-rounding effect, not a model error.",
             "verification-analytic", units="K"),
        _row("Actual compressor work = ideal / eta_s", "Category 6 — SSSF devices",
             r"w = w_s/\eta_s", c.w / 0.8, c2.w, 1e-12, "Definition of isentropic efficiency (extension beyond AME 310).",
             "verification-analytic", units="J/kg"),
        _row("Isentropic compression generates no entropy", "Category 6 — second law (extension)",
             r"\dot S_{gen} = \dot m [C_p \ln(T_2/T_1) - R \ln(P_2/P_1)]", 0.0, c.s_gen_dot, 1e-9,
             "Reversible adiabatic compression: s_gen = 0.", "physical-consistency", tol_type="abs", units="W/K"),
        _row("Actual compression generates entropy", "Category 6 — second law (extension)",
             r"\dot S_{gen} > 0", 0.0, c2.s_gen_dot, 0.0, "Irreversible compression must have s_gen > 0.",
             "physical-consistency", passed=c2.s_gen_dot > 0, units="W/K"),
    ]


def _cfg_analytic(**kw):
    base = dict(eps_ac=1.0, hA=0.0, t_fill_max=60.0, P_cutoff=None, t_end=60.0, m_dot_rated=1e-3,
                V_tank=0.005, P0_tank=101_325.0, T0_tank=298.15, T_amb=298.15, T_in=298.15)
    base.update(kw)
    return FillConfig(**base)


def check_tank_analytic():
    rows = []
    # (a) insulated fill: ideal aftercooler (eps = 1) delivers constant T_i = T_amb
    cfg = _cfg_analytic()
    r = simulate_fill(cfg)
    m_a, T_a = an.fill_constant_inlet(r.t, r.summary["m0"], cfg.T0_tank, cfg.m_dot_rated, cfg.T_amb)
    err = np.max(np.abs(r.data["T"] - T_a) / T_a)
    rows.append(_row("Insulated fill T(t) vs closed form", "Category 6 — transient tank",
                     r"T = kT_i + (T_0 - kT_i)\,m_0/m", 0.0, err, 1e-6,
                     "Max relative error over the whole fill (expected 0). Derived by separating variables in "
                     "m c_v dT/dt = m_dot (c_p T_i - c_v T).", "verification-analytic", tol_type="abs"))
    # cheat-sheet formula T2 = k Ti P2 / (P2 + P1 (k Ti/T1 - 1))
    T2_cs = an.insulated_fill_T2_from_P2(r.summary["P_final"], cfg.P0_tank, cfg.T0_tank, cfg.T_amb, k=CP_AIR / CV_AIR)
    rows.append(_row("Insulated fill: AME 310 cheat-sheet formula", "Category 6 — transient tank",
                     r"T_2 = \frac{kT_iP_2}{P_2 + P_1(kT_i/T_1 - 1)}", T2_cs, r.summary["T_final"], 1e-6,
                     "Final temperature vs the course's derived USUF result (same P2).", "verification-course"))
    mi = an.mass_admitted_insulated(cfg.P0_tank, r.summary["P_final"], cfg.V_tank, cfg.T_amb, k=CP_AIR / CV_AIR)
    rows.append(_row("Insulated fill: admitted mass formula", "Category 6 — transient tank",
                     r"m_i = V(P_2 - P_1)/(k R T_i)", mi, r.summary["mass_added"], 1e-6,
                     "Cheat sheet J: mass to fill as a function of P.", "verification-course", units="kg"))
    # (c) fill with wall heat loss
    cfg = _cfg_analytic(hA=2.0, T_amb=290.0, T0_tank=300.0)
    r = simulate_fill(cfg)
    # with eps = 1 the inlet is at T_amb = 290 K
    m_c, T_c = an.fill_constant_inlet(r.t, r.summary["m0"], cfg.T0_tank, cfg.m_dot_rated, cfg.T_amb, hA=cfg.hA,
                                      T_amb=cfg.T_amb)
    err = np.max(np.abs(r.data["T"] - T_c) / T_c)
    rows.append(_row("Fill with wall heat loss vs closed form", "Category 6 — transient tank",
                     r"T = B/A + (T_0 - B/A)(m_0/m)^{A/(c_v\dot m)}", 0.0, err, 1e-6,
                     "A = m_dot c_v + hA, B = m_dot c_p T_i + hA T_amb (derivation on this page).",
                     "verification-analytic", tol_type="abs"))
    # (d) evacuated limit T -> k T_i
    cfg = _cfg_analytic(P0_tank=50.0, t_end=60.0, t_fill_max=60.0)
    r = simulate_fill(cfg)
    rows.append(_row("Evacuated-tank limit T2 -> k T_i", "Category 6 — transient tank", r"u_2 = h_i \Rightarrow T_2 = kT_i",
                     an.fill_constant_inlet(60.0, r.summary["m0"], cfg.T0_tank, cfg.m_dot_rated, cfg.T_amb)[1],
                     r.summary["T_final"], 1e-6, f"Course derivation; k T_i = {K_AIR * cfg.T_amb:.1f} K "
                     "(tank starts at 50 Pa, so the residual initial gas shifts the value slightly).",
                     "verification-analytic", units="K"))
    # (e) isothermal limit
    cfg = _cfg_analytic(hA=1e4, method="Radau", rtol=1e-8)   # stiff: tau = m cv / hA ~ 0.4 ms -> implicit solver
    r = simulate_fill(cfg)
    rows.append(_row("Isothermal limit (hA -> infinity)", "Category 6 — transient tank", r"T \to T_{amb}",
                     cfg.T_amb, r.summary["T_max"], 1e-3, "A very conductive wall keeps the gas at ambient temperature.",
                     "verification-analytic", units="K"))
    # (f) sealed tank cooling after the fill (closed system)
    cfg = FillConfig(eps_ac=0.3, hA=1.5, P_cutoff=700e3, t_fill_max=120, t_end=300.0)
    r = simulate_fill(cfg)
    tc = r.summary["t_cutoff"]
    i0 = int(np.searchsorted(r.t, tc, side="left"))   # first sample AT the cut-off instant
    t_h = r.t[i0:] - tc; T_start = r.data["T"][i0]
    T_ex, tau = an.closed_tank_cooling(t_h, T_start, cfg.T_amb, r.data["m"][i0], cfg.hA)
    err = np.max(np.abs(r.data["T"][i0:] - T_ex) / T_ex)
    rows.append(_row("Sealed-tank cooling vs exponential", "Category 6 — transient tank",
                     r"T = T_{amb} + (T_2 - T_{amb}) e^{-t/\tau},\ \tau = m c_v/hA", 0.0, err, 1e-6,
                     f"After the compressor stops the tank is a control mass (tau = {tau:.1f} s).",
                     "verification-analytic", tol_type="abs"))
    P_course = r.data["P"][i0] * r.data["T"][-1] / r.data["T"][i0]
    rows.append(_row("Sealed tank: P3 = P2 T3/T2", "Category 6 — transient tank", r"P_3 = P_2\,T_3/T_2",
                     P_course, r.data["P"][-1], 1e-9, "Constant m and V: pressure follows temperature (course sample 15c).",
                     "verification-course", units="Pa"))
    # (g) choked blowdown
    cfg = FillConfig(m_dot_rated=0.0, t_fill_max=0.0, P_cutoff=None, P0_tank=900e3, T0_tank=300.0, hA=0.0,
                     CdA_vent=2e-6, t_vent_open=0.0, t_end=4.0, T_amb=300.0)
    r = simulate_fill(cfg)
    choked = r.data["P"] > cfg.P_amb / 0.5283 * 1.02
    P_ex, T_ex = an.choked_blowdown(r.t[choked], cfg.P0_tank, cfg.T0_tank, cfg.V_tank, cfg.CdA_vent)
    err = np.max(np.abs(r.data["P"][choked] - P_ex) / P_ex)
    rows.append(_row("Adiabatic choked blowdown vs closed form", "Category 6 — transient tank (depletion)",
                     r"P/P_0 = \left(1 + \tfrac{k-1}{2} a t\right)^{-2k/(k-1)}", 0.0, err, 1e-6,
                     "Mass depletion through the launch/vent orifice while choked.", "verification-analytic", tol_type="abs"))
    return rows


def check_course_sample15():
    ref = an.COURSE_SAMPLE15
    V, P1, T1 = 1.0, 100e3, 300.0
    m1 = P1 * V / (R_AIR * T1); m2 = 600e3 * V / (R_AIR * 550.0)
    t_end = 100.0; mdot = (m2 - m1) / t_end
    res = fill_generic(V, P1, T1, mdot, lambda a: 300.0 + 40.0 * a, Q_dot=-40e3 / t_end,
                       W_dot=-ref["E"] * 1e3 / t_end, t_end=t_end)
    return [
        _row("Course sample 15: final temperature", "Category 6 — transient tank",
             r"m_2u_2 - m_1u_1 = Q - W + \int h_i\,dm_i", ref["T2"], res["T2"], 5e-3,
             "Integrating the professor's data (inlet T = 300 + 40a, E = 354.2 kJ, Q = -40 kJ) must land on 550 K.",
             "verification-course", units="K"),
        _row("Course sample 15: final pressure", "Category 6 — transient tank", r"P_2 = m_2 R T_2 / V",
             ref["P2"] * 1e3, res["P2"], 5e-3, "Ideal-gas law at the shut-off state.", "verification-course", units="Pa"),
    ]


def check_conservation():
    cfg = FillConfig(CdA_vent=1e-6, t_vent_open=150.0, t_end=200.0)
    r = simulate_fill(cfg)
    s = r.summary
    rows = [
        _row("Tank mass conservation (post-processed)", "Category 6 — conservation",
             r"m(t) - m_0 = \int \dot m_i dt - \int \dot m_e dt", 0.0, s["mass_res_rel"], 1e-4,
             "Max |residual| / mass admitted over a fill + hold + vent run (trapezoid integration of saved flows).",
             "conservation", tol_type="abs"),
        _row("Tank energy conservation (post-processed)", "Category 6 — conservation",
             r"U(t) - U_0 = \int(\dot Q + \dot m_i h_i - \dot m_e h_e)dt", 0.0, s["energy_res_rel"], 1e-4,
             "Max |residual| / max(|dU|, H_in).  Integrals are computed AFTER the solve, not inside it.",
             "conservation", tol_type="abs"),
        _row("Whole-system energy (compressor + aftercooler + tank)", "Category 6 — conservation",
             r"\Delta U = \int \dot m h_1 dt - W + Q_{ac} + Q_{wall} - H_e", 0.0, s["big_res_rel"], 1e-4,
             "Big control volume around all three devices: internal streams cancel (course method H step 5).",
             "conservation", tol_type="abs"),
    ]
    r2 = simulate_fill(replace(cfg, n_out=2 * cfg.n_out))
    ratio = s["energy_res_max"] / max(r2.summary["energy_res_max"], 1e-30)
    rows.append(_row("Energy residual is quadrature error (O(dt^2))", "Category 6 — conservation",
                     r"\text{residual}(N)/\text{residual}(2N) \approx 4", 4.0, ratio, 0.15,
                     "Doubling the output sampling cuts the residual ~4x, proving it comes from the trapezoid rule "
                     "used in post-processing, not from the ODE solution.", "numerical"))
    rows.append(_row("Entropy generated in the tank >= 0", "Category 6 — second law (extension)",
                     r"S_{gen} = \Delta S - \int \dot m_i s_i + \int \dot m_e s_e - \int \dot Q/T_b \ge 0",
                     0.0, s["S_gen_tank_total"], 0.0, f"Total tank S_gen = {s['S_gen_tank_total']:.3f} J/K (mixing of hot "
                     "inflow + heat transfer across a finite dT).", "physical-consistency",
                     passed=s["S_gen_tank_min"] > -1e-5 * max(1.0, s["S_gen_tank_total"]), units="J/K"))
    # Checked at EVERY saved time, not only at the end (this run vents to atmosphere after 150 s, so the
    # final ΔΦ is near zero and would make the check trivial). Reported at the instant of peak stored exergy.
    d = r.data
    dPhi_t = d["Phi"] - d["Phi"][0]
    W_t = d["cum_W_elec"]
    k = int(np.argmax(dPhi_t))
    rows.append(_row("Stored exergy cannot exceed electrical work", "Category 6 — second law (extension)",
                     r"\Phi(t) - \Phi_0 \le W_{elec}(t)\ \forall t", W_t[k], dPhi_t[k], 0.0,
                     f"Expected column = W_elec up to the instant of peak stored exergy (t = {d['t'][k]:.1f} s); "
                     f"calculated = peak ΔΦ. Ratio = {dPhi_t[k] / W_t[k]:.3f} (second-law efficiency of charging "
                     "at that instant). Holds at all saved times.", "physical-consistency",
                     passed=bool(np.all(dPhi_t <= W_t + 1e-9)), units="J"))
    return rows


def check_numerics():
    rows = []
    cfg = FillConfig(P_cutoff=None, t_fill_max=40.0, t_end=40.0, hA=1.5, eps_ac=0.6)
    ref = simulate_fill(replace(cfg, rtol=1e-12))
    Pref = ref.summary["P_final"]
    errs = []
    dts = [2.0, 1.0, 0.5, 0.25]
    for dt in dts:
        t, m, T = rk4_fill(cfg, dt)
        errs.append(abs(m[-1] * R_AIR * T[-1] / cfg.V_tank - Pref))
    orders = [math.log2(errs[i] / errs[i + 1]) for i in range(len(errs) - 1)]
    rows.append(_row("RK4 time-step convergence order", "Numerical methods",
                     r"p = \log_2(e_{\Delta t}/e_{\Delta t/2})", 4.0, orders[-1], 0.1,
                     "Independent fixed-step RK4 vs the adaptive DOP853 reference; errors at dt = "
                     + ", ".join(f"{d:g}s: {e:.2e} Pa" for d, e in zip(dts, errs)), "numerical"))
    t, m, T = rk4_fill(cfg, 0.05)
    rows.append(_row("RK4 (dt = 0.05 s) vs DOP853 final pressure", "Numerical methods", r"P_{RK4} \approx P_{DOP853}",
                     Pref, m[-1] * R_AIR * T[-1] / cfg.V_tank, 1e-8, "Two different integrators agree.", "numerical", units="Pa"))
    loose = simulate_fill(replace(cfg, rtol=1e-6))
    rows.append(_row("Solver tolerance independence", "Numerical methods", r"P(rtol = 10^{-6}) \approx P(10^{-12})",
                     Pref, loose.summary["P_final"], 1e-5, "Results do not change materially with solver settings.",
                     "numerical", units="Pa"))
    return rows


def check_launcher():
    rows = []
    L = simulate_launch(LaunchConfig())
    rows.append(_row("Launcher: control-mass energy balance", "Pneumatic catapult", r"\Delta U_{gas} = -W_b",
                     0.0, L.summary["energy_res_rel"], 1e-4, "Gas in tank + cylinder is a closed adiabatic system.",
                     "conservation", tol_type="abs"))
    rows.append(_row("Launcher: piston work-energy balance", "Pneumatic catapult",
                     r"W_b = P_0\Delta V + KE + W_{fric} + \Delta PE", 0.0, L.summary["piston_res_rel"], 1e-4,
                     "Boundary work splits into atmosphere push-back, kinetic energy, friction and height.",
                     "conservation", tol_type="abs"))
    rows.append(_row("Launcher: useful work <= exergy decrease", "Pneumatic catapult (extension)",
                     r"W_b - P_0\Delta V \le \Phi_1 - \Phi_2", L.summary["Phi_initial"] - L.summary["Phi_final"],
                     L.summary["W_useful"], 0.0, "Second law: the catapult cannot extract more than the stored exergy drop.",
                     "physical-consistency", passed=L.summary["W_useful"] <= L.summary["Phi_initial"] - L.summary["Phi_final"],
                     units="J"))
    # reversible limit: as the valve becomes unrestrictive (and friction/incline are removed) the expansion of
    # the whole gas (tank + cylinder) approaches reversible adiabatic, W = (P2V2 - P1V1)/(1 - k).
    errs = []
    for CdA in (1e-4, 2e-4, 4e-4):
        cfg = LaunchConfig(CdA_valve=CdA, F_fric=0.0, theta_deg=0.0, V_dead=2e-5)
        Lr = simulate_launch(cfg)
        V1 = cfg.V_tank + cfg.V_dead; V2 = V1 + cfg.area * cfg.stroke
        P1 = (cfg.P_tank * cfg.V_tank + cfg.P_amb * cfg.V_dead) / V1     # mixed initial pressure (equal T)
        W_poly = an.polytropic_work(P1, V1, P1 * (V1 / V2) ** K_AIR, V2, K_AIR)
        errs.append(abs(Lr.summary["W_b"] - W_poly) / W_poly)
    rows.append(_row("Launcher reversible limit = polytropic work (n = k)", "Pneumatic catapult",
                     r"W = \frac{P_2V_2 - P_1V_1}{1 - n}", W_poly, Lr.summary["W_b"], 1e-2,
                     "With an unrestrictive valve the expansion approaches reversible adiabatic (cheat sheet C). "
                     f"Relative gap for CdA = 1e-4, 2e-4, 4e-4 m^2: " + ", ".join(f"{e:.2%}" for e in errs),
                     "verification-analytic", units="J"))
    rows.append(_row("Launcher: valve losses vanish as the valve opens", "Pneumatic catapult",
                     r"|W_b - W_{rev}| \downarrow \text{ as } C_dA \uparrow", 0.0, float(errs[0] > errs[1] > errs[2]), 0.0,
                     "Monotonic approach to the reversible result (throttling irreversibility decreases).", "numerical",
                     passed=errs[0] > errs[1] > errs[2]))
    rows.append(_row("Launcher: entropy generated >= 0", "Pneumatic catapult (extension)", r"S_{gen} = \Delta S_{gas} \ge 0",
                     0.0, L.summary["S_gen"], 0.0, "Throttling through the launch valve is irreversible.",
                     "physical-consistency", passed=L.summary["S_gen"] >= 0, units="J/K"))
    return rows


# =============================================================================================
# AIRCRAFT SYSTEMS
# =============================================================================================
def check_aircraft():
    rows = []
    for h, Tr, Pr, rr in an.isa_reference()[1:]:
        T, P, rho = isa(h)
        rows.append(_row(f"ISA at {h:.0f} m: pressure", "Aircraft — atmosphere", r"P = P_0 (T/T_0)^{g/(RL)}", Pr, P, 1e-3,
                         "U.S. Standard Atmosphere 1976 table value.", "verification-reference", units="Pa"))
        rows.append(_row(f"ISA at {h:.0f} m: density", "Aircraft — atmosphere", r"\rho = P/(RT)", rr, rho, 1.5e-3,
                         "Table value; R = 287.0 vs 287.05 accounts for the small difference.", "verification-reference",
                         units="kg/m^3"))
    p = dict(Ns=4, Np=2, R_cell=0.006, eta_esc=0.95, eta_m=0.85)
    d = drivetrain(400.0, 0.7, p)
    I_cell = d["I"] / 2
    rows.append(_row("Battery: pack heat = sum of cell heats", "Aircraft — electrical", r"I^2 R_{pack} = N_sN_p (I/N_p)^2 R_{cell}",
                     4 * 2 * I_cell ** 2 * 0.006, d["Q_batt"], 1e-12, "Series/parallel resistance consistency (4S2P).",
                     "verification-analytic", units="W"))
    rows.append(_row("Battery: chemical power = terminal power + Joule heat", "Aircraft — electrical",
                     r"V_{oc} I = V_t I + I^2 R", d["P_chem"], d["V_t"] * d["I"] + d["Q_batt"], 1e-12,
                     "Electrical energy balance on the pack.", "conservation", units="W"))
    rows.append(_row("Drivetrain energy balance", "Aircraft — electrical",
                     r"P_{chem} = Q_{batt} + Q_{esc} + Q_{motor} + P_{shaft}", d["P_chem"],
                     d["Q_batt"] + d["Q_esc"] + d["Q_motor"] + d["P_shaft"], 1e-12, "Every watt is accounted for.",
                     "conservation", units="W"))
    rho = 1.225; D = 0.33; A = math.pi * D * D / 4
    ps = prop_state(300.0, 0.8, 0.0, rho, D)
    rows.append(_row("Propeller static thrust (momentum theory)", "Aircraft — propeller", r"T_0 = (2\rho A P^2)^{1/3}",
                     (2 * rho * A * 240.0 ** 2) ** (1 / 3), ps["T"], 1e-9, "Actuator-disk closed form.",
                     "verification-analytic", units="N"))
    pf = prop_state(300.0, 0.8, 15.0, rho, D)
    rows.append(_row("Propeller CV energy: shaft work -> slipstream KE", "Aircraft — propeller",
                     r"\eta_{prof} P = \dot m (V_e^2 - V^2)/2", 240.0, pf["m_dot"] * (pf["V_e"] ** 2 - 15.0 ** 2) / 2, 1e-8,
                     "SSSF energy equation with delta h = 0 and delta KE retained.", "conservation", units="W"))
    rows.append(_row("Propeller CV momentum", "Aircraft — propeller", r"T = \dot m (V_e - V)", pf["T"],
                     pf["m_dot"] * (pf["V_e"] - 15.0), 1e-8, "Momentum balance on the stream tube.", "conservation", units="N"))
    # course stirred-tank problem solved with the lumped-component stepper used in flight
    ref = an.COURSE_STIRRED_TANK
    mc = ref["m"] * ref["c"] * 1e3; hA = ref["m_dot"] * ref["c"] * 1e3; Qnet = (ref["Q_dot"] - ref["W_dot"]) * 1e3
    T = ref["T1"]; dt = 0.5; t = 0.0; out = {}
    marks = {600: None, 1200: None, 1800: None, 3600: None}
    while t < 3600 - 1e-9:
        T = lumped_euler(T, Qnet, hA, ref["Ti"], mc, dt); t += dt
        for mk in marks:
            if abs(t - mk) < 1e-6:
                marks[mk] = T
    for mk, Tref in ref["table"][1:]:
        rows.append(_row(f"Course well-stirred tank T at {mk // 60} min", "Aircraft — lumped thermal model",
                         r"mc\,dT/dt = \dot Q - \dot W + \dot m c(T_i - T)", Tref, marks[mk], 5e-3,
                         "Same first-order ODE as the battery/ESC/motor models; course solution table (rounded to 0.1 °C).",
                         "verification-course", units="°C"))
    tex = an.lumped_step_response(3600.0, ref["T1"], ref["T_inf"], ref["tau_s"])
    return rows


def check_flight():
    """Flight-model time-step convergence and energy-ledger identity on a scripted flight."""
    from .aircraft import build_params
    from .flight import new_state, step
    from game.catalog import DEFAULT_BUILD
    p = build_params(DEFAULT_BUILD); env = {"dT": 0.0, "elev": 0.0}

    def run(dt):
        s = new_state(p, env)
        n = int(round(20.0 / dt))
        for i in range(n):
            t = i * dt
            V = math.sqrt(s["vx"] ** 2 + s["vz"] ** 2)
            c = {"throttle": 0.8, "elevator": 0.35 if t > 3.0 and t < 6.0 else 0.0, "aileron": 0.2 if 10 < t < 13 else 0.0}
            step(s, c, p, env, dt)
        return s
    s1, s2, s3 = run(1 / 120), run(1 / 240), run(1 / 480)
    d12 = math.dist((s1["x"], s1["y"], s1["z"]), (s2["x"], s2["y"], s2["z"]))
    d23 = math.dist((s2["x"], s2["y"], s2["z"]), (s3["x"], s3["y"], s3["z"]))
    rows = [_row("Flight model time-step convergence (first order)", "Aircraft — flight model",
                 r"\|x_{\Delta t} - x_{\Delta t/2}\| / \|x_{\Delta t/2} - x_{\Delta t/4}\| \approx 2", 2.0, d12 / d23, 0.35,
                 f"Semi-implicit Euler: position differences {d12:.3f} m and {d23:.3f} m after 20 s.", "numerical")]
    ledger = s3["Q_b"] + s3["Q_e"] + s3["Q_m"] + s3["E_prop_loss"] + s3["E_thrust"]
    rows.append(_row("Flight energy ledger closes", "Aircraft — flight model",
                     r"E_{chem} = Q_{batt} + Q_{esc} + Q_{mot} + E_{prop,loss} + \int T V\,dt", s3["E_chem"], ledger, 1e-9,
                     "Chemical energy released is fully split into heat, propeller losses and thrust work.", "conservation",
                     units="J"))
    return rows


def run_all():
    rows = []
    for fn in (check_course_X4, check_compressor_ideal, check_tank_analytic, check_course_sample15,
               check_conservation, check_numerics, check_launcher, check_aircraft, check_flight):
        try:
            rows.extend(fn())
        except Exception as e:  # a crashing check is reported as a FAILED row, never hidden
            rows.append(dict(name=fn.__name__, category="(error)", relation="", expected=float("nan"),
                             calculated=float("nan"), abs_err=float("nan"), rel_err=float("nan"), tol=0, tol_type="",
                             passed=False, explanation=f"Check raised {type(e).__name__}: {e}", kind="error", units=""))
    return rows
