"""
ENGINEERING INVESTIGATIONS (parameter studies).  Each function runs the real models and returns
(DataFrame, observations), where the observations are generated FROM the computed numbers (no
pre-written conclusions).  Used by the Investigations page and by investigations/run_all.py.

Category 6:  1 pressure ratio · 2 compressor efficiency · 3 tank heat transfer · 4 mass flow & initial state
             5 aftercooler effectiveness (fixed duration AND fixed target pressure)
Aircraft:    6 payload · 7 ambient temperature & cooling · 8 throttle strategy
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from engine.tank_system import FillConfig, simulate_fill
from engine.aircraft import build_params, level_flight, steady_temperatures, performance_summary
from engine.electric import drivetrain
from engine.propeller import prop_state
from engine.atmosphere import isa
from game.catalog import DEFAULT_BUILD

K0 = 273.15
BASE = FillConfig(n_out=600)

META = {
    1: dict(title="Inv 1 · Effect of pressure ratio (cut-off pressure)", cat="Category 6",
            question="How do compressor discharge temperature, work and fill time change as the tank is charged to higher pressure?",
            hypothesis="Higher pressure ratio → higher T₂ and more work per kg (T₂ ∝ r^((k−1)/k)).",
            indep="Cut-off pressure P_cut (300–1000 kPa abs)", dep="T₂,max · W_elec · t_fill · m stored · η_II",
            const="ṁ = 1 g/s, η_s = 0.75, ε = 0.70, V = 5 L, hA = 1.5 W/K, T_amb = 25 °C"),
    2: dict(title="Inv 2 · Effect of compressor isentropic efficiency", cat="Category 6",
            question="How much extra electrical work and discharge temperature does an inefficient compressor cost?",
            hypothesis="W and T₂ − T₁ scale with 1/η_s for the same pressure ratio.",
            indep="η_s (0.50–1.00)", dep="T₂,max · W_elec · η_II · stored exergy",
            const="P_cut = 800 kPa, ṁ = 1 g/s, ε = 0.70, V = 5 L"),
    3: dict(title="Inv 3 · Effect of tank-wall heat transfer (hA)", cat="Category 6",
            question="How does heat loss through the tank wall change the stored mass, final pressure and pressure sag?",
            hypothesis="Larger hA → cooler gas → more mass for the same cut-off pressure, but larger sag if hot gas is stored.",
            indep="hA (0–20 W/K)", dep="T at cut-off · m stored · P after 3 min · fill time",
            const="ṁ = 1 g/s, η_s = 0.75, ε = 0.70, P_cut = 800 kPa"),
    4: dict(title="Inv 4 · Effect of mass flow rate and initial tank state", cat="Category 6",
            question="How do the compressor mass flow and the tank's initial pressure set the fill time and tank temperature?",
            hypothesis="t_fill ≈ Δm/ṁ; a pre-pressurised tank needs less mass and reaches a lower peak temperature.",
            indep="ṁ (0.25–3 g/s) and P₀ (101–400 kPa)", dep="t_fill · T_tank,max · W_elec",
            const="η_s = 0.75, ε = 0.70, P_cut = 800 kPa, hA = 1.5 W/K"),
    5: dict(title="Inv 5 · Effect of aftercooler effectiveness (fixed duration AND fixed target)", cat="Category 6",
            question="Does a better aftercooler store more air? Compare a fixed fill time with a fixed target pressure.",
            hypothesis="Fixed duration: ε barely changes the stored mass (ṁ is prescribed) but lowers T and P. Fixed target: "
                       "higher ε → cooler, denser gas → more time and mass to reach P_cut, less sag afterwards.",
            indep="ε (0–0.95)", dep="(a) P, T, m at 30 s · (b) t_fill, m, P after cool-down, W_elec",
            const="ṁ = 1 g/s, η_s = 0.75, hA = 1.5 W/K, V = 5 L"),
    6: dict(title="Inv 6 · Effect of payload on aircraft performance and heating", cat="Aircraft",
            question="How does payload change stall speed, power required, endurance and component temperatures?",
            hypothesis="V_stall ∝ √W; power required at best-endurance speed ∝ W^1.5; heating rises with current.",
            indep="Payload (0–2.5 kg, cargo fuselage)", dep="V_stall · P_chem at best endurance · endurance · steady T_ESC",
            const="Heavy-lift cargo build, sea level ISA"),
    7: dict(title="Inv 7 · Effect of ambient temperature and cooling design", cat="Aircraft",
            question="How do hot days and cooling inlets change component temperatures at full throttle?",
            hypothesis="Steady T = T_amb + Q̇/hA: a hotter day shifts all temperatures up ~1:1; better cooling raises hA.",
            indep="ISA ΔT (−20 to +35 K) × cooling option", dep="Steady ESC / battery / motor temperatures at full throttle",
            const="Default trainer build, climb speed 1.3 V_stall, sea level"),
    8: dict(title="Inv 8 · Effect of throttle strategy on climb energy and heating", cat="Aircraft",
            question="Is it better to climb at full throttle or at partial throttle?",
            hypothesis="Full throttle reaches altitude sooner; partial throttle draws lower current (I²R) and heats less.",
            indep="Climb throttle (0.5–1.0)", dep="Time and chemical energy to climb 100 m · peak temperatures",
            const="Default trainer build, quasi-steady climb at 1.3 V_stall, sea level"),
}


def _fill(**kw):
    return simulate_fill(replace(BASE, **kw))


def inv1():
    rows = []
    for Pc in np.round(np.arange(300e3, 1001e3, 50e3)):
        r = _fill(P_cutoff=float(Pc), t_end=60.0, t_fill_max=120.0, P_tank_limit=1.2e6)
        s = r.summary
        rows.append({"P_cut [kPa]": Pc / 1e3, "r = P2/P1": Pc / BASE.P_in, "T2,max [°C]": s["T2_max"] - K0, "W_elec [kJ]": s["W_elec_total"] / 1e3,
                     "t_fill [s]": s["t_cutoff"], "m stored [g]": s["mass_added"] * 1e3, "W per g [J/g]": s["W_elec_total"] / (s["mass_added"] * 1e3),
                     "eta_II": s["eta_II"]})
    df = pd.DataFrame(rows)
    a, b = df.iloc[0], df.iloc[-1]
    obs = [f"Raising P_cut from {a['P_cut [kPa]']:.0f} to {b['P_cut [kPa]']:.0f} kPa raised T₂,max from {a['T2,max [°C]']:.0f} °C to "
           f"{b['T2,max [°C]']:.0f} °C and the electrical work from {a['W_elec [kJ]']:.2f} to {b['W_elec [kJ]']:.2f} kJ.",
           f"Work per gram stored rose from {a['W per g [J/g]']:.0f} to {b['W per g [J/g]']:.0f} J/g: each extra gram is compressed "
           "to a higher pressure ratio, so it costs more (the SSSF work ṁ(h₂ − h₁) grows with r).",
           f"η_II changed from {a['eta_II']:.3f} to {b['eta_II']:.3f}."]
    return df, obs


def inv2():
    rows = []
    for eta in np.round(np.arange(0.50, 1.001, 0.05), 2):
        r = _fill(eta_s=float(eta), t_end=60.0)
        s = r.summary
        rows.append({"eta_s": eta, "T2,max [°C]": s["T2_max"] - K0, "W_elec [kJ]": s["W_elec_total"] / 1e3, "eta_II": s["eta_II"],
                     "Phi stored [kJ]": s["dPhi"] / 1e3, "t_fill [s]": s["t_cutoff"]})
    df = pd.DataFrame(rows)
    a, b = df.iloc[0], df.iloc[-1]
    obs = [f"From η_s = {a['eta_s']:.2f} to {b['eta_s']:.2f}, T₂,max fell from {a['T2,max [°C]']:.0f} °C to {b['T2,max [°C]']:.0f} °C "
           f"and W_elec fell from {a['W_elec [kJ]']:.2f} to {b['W_elec [kJ]']:.2f} kJ (ratio {a['W_elec [kJ]'] / b['W_elec [kJ]']:.2f}).",
           f"The exergy stored changed only from {a['Phi stored [kJ]']:.2f} to {b['Phi stored [kJ]']:.2f} kJ, so η_II rose from "
           f"{a['eta_II']:.3f} to {b['eta_II']:.3f}: the extra work of an inefficient compressor ends up as heat rejected in the aftercooler and tank wall."]
    return df, obs


def inv3():
    rows = []
    for hA in [0.0, 0.5, 1.0, 1.5, 2.5, 4, 6, 10, 15, 20]:
        r = _fill(hA=float(hA), t_end=180.0)
        s = r.summary; d = r.data
        i = int(np.searchsorted(r.t, s["t_cutoff"])) if s["t_cutoff"] else len(r.t) - 1
        rows.append({"hA [W/K]": hA, "T at cut-off [°C]": d["T"][i] - K0, "t_fill [s]": s["t_cutoff"], "m stored [g]": s["mass_added"] * 1e3,
                     "P at 180 s [kPa]": s["P_final"] / 1e3, "Q_wall [kJ]": s["Q_wall_total"] / 1e3})
    df = pd.DataFrame(rows)
    a, b = df.iloc[0], df.iloc[-1]
    obs = [f"Insulated (hA = 0): gas reached {a['T at cut-off [°C]']:.0f} °C at cut-off and the tank held {a['P at 180 s [kPa]']:.0f} kPa at 180 s.",
           f"With hA = {b['hA [W/K]']:.0f} W/K the gas reached only {b['T at cut-off [°C]']:.0f} °C, the fill took {b['t_fill [s]']:.1f} s instead of "
           f"{a['t_fill [s]']:.1f} s and stored {b['m stored [g]']:.2f} g instead of {a['m stored [g]']:.2f} g (cooler gas is denser at the same P).",
           f"Pressure at 180 s vs. hA: " + ", ".join(f"{r['hA [W/K]']:g} W/K → {r['P at 180 s [kPa]']:.0f} kPa" for _, r in df.iterrows()) +
           ". The sag after cut-off exists only when the wall can reject heat; a very high hA keeps the gas near ambient during the "
           "fill, so there is little left to lose afterwards."]
    return df, obs


def inv4():
    rows = []
    for md in [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 2.5, 3.0]:
        for P0 in [101325.0, 200e3, 400e3]:
            r = _fill(m_dot_rated=md * 1e-3, P0_tank=P0, t_end=120.0, t_fill_max=200.0)
            s = r.summary
            rows.append({"m_dot [g/s]": md, "P0 [kPa]": P0 / 1e3, "t_fill [s]": s["t_cutoff"], "T_tank,max [°C]": s["T_max"] - K0,
                         "W_elec [kJ]": s["W_elec_total"] / 1e3, "m added [g]": s["mass_added"] * 1e3})
    df = pd.DataFrame(rows)
    a = df[(df["m_dot [g/s]"] == 0.5) & (df["P0 [kPa]"] < 102)].iloc[0]; b = df[(df["m_dot [g/s]"] == 2.0) & (df["P0 [kPa]"] < 102)].iloc[0]
    c = df[(df["m_dot [g/s]"] == 1.0) & (df["P0 [kPa]"] < 102)].iloc[0]; e = df[(df["m_dot [g/s]"] == 1.0) & (df["P0 [kPa]"] == 400)].iloc[0]
    obs = [f"Quadrupling ṁ from 0.5 to 2.0 g/s cut the fill time from {a['t_fill [s]']:.1f} s to {b['t_fill [s]']:.1f} s "
           f"(ratio {a['t_fill [s]'] / b['t_fill [s]']:.2f}) and raised the peak tank temperature from {a['T_tank,max [°C]']:.0f} to "
           f"{b['T_tank,max [°C]']:.0f} °C (less time for wall cooling).",
           f"Starting at 400 kPa instead of atmospheric (ṁ = 1 g/s) needed only {e['m added [g]']:.2f} g instead of {c['m added [g]']:.2f} g "
           f"and {e['W_elec [kJ]']:.2f} kJ instead of {c['W_elec [kJ]']:.2f} kJ."]
    return df, obs


def inv5():
    ra, rb = [], []
    for eps in [0.0, 0.2, 0.4, 0.6, 0.7, 0.8, 0.9, 0.95]:
        r = _fill(eps_ac=eps, P_cutoff=None, t_fill_max=30.0, t_end=30.0, P_tank_limit=2e6)
        s = r.summary
        ra.append({"eps": eps, "P at 30 s [kPa]": s["P_final"] / 1e3, "T at 30 s [°C]": s["T_final"] - K0, "m stored [g]": s["mass_added"] * 1e3,
                   "Q_ac [kJ]": -s["Q_ac_total"] / 1e3, "W_elec [kJ]": s["W_elec_total"] / 1e3})
        r = _fill(eps_ac=eps, P_cutoff=800e3, t_end=180.0)
        s = r.summary
        rb.append({"eps": eps, "t_fill [s]": s["t_cutoff"], "m stored [g]": s["mass_added"] * 1e3, "P at 180 s [kPa]": s["P_final"] / 1e3,
                   "W_elec [kJ]": s["W_elec_total"] / 1e3, "Q_ac [kJ]": -s["Q_ac_total"] / 1e3})
    da, db = pd.DataFrame(ra), pd.DataFrame(rb)
    a0, a1, b0, b1 = da.iloc[0], da.iloc[-1], db.iloc[0], db.iloc[-1]
    dm = abs(a1['m stored [g]'] - a0['m stored [g]'])
    mtxt = (f"left the stored mass unchanged at {a0['m stored [g]']:.2f} g" if dm < 0.005 else
            f"changed the stored mass only from {a0['m stored [g]']:.2f} to {a1['m stored [g]']:.2f} g")
    obs = [f"(a) Fixed 30 s fill: raising ε from 0 to {a1['eps']:.2f} {mtxt} (the compressor prescribes ṁ) but lowered the tank temperature from {a0['T at 30 s [°C]']:.0f} to "
           f"{a1['T at 30 s [°C]']:.0f} °C and the pressure from {a0['P at 30 s [kPa]']:.0f} to {a1['P at 30 s [kPa]']:.0f} kPa.",
           f"(b) Fixed 800 kPa target: the fill took {b0['t_fill [s]']:.1f} s at ε = 0 and {b1['t_fill [s]']:.1f} s at ε = {b1['eps']:.2f}, "
           f"storing {b0['m stored [g]']:.2f} vs {b1['m stored [g]']:.2f} g; after cooling to 180 s the tank held {b0['P at 180 s [kPa]']:.0f} vs "
           f"{b1['P at 180 s [kPa]']:.0f} kPa.",
           "So the answer depends on the question: for a fixed time an aftercooler lowers the pressure reached; for a fixed target "
           "pressure it stores more usable air that keeps its pressure."]
    return (da, db), obs


CARGO = dict(DEFAULT_BUILD, fuselage="fus_cargo", wing="wing_cargo", motor="mot_pro", propeller="prop_15",
             battery="bat_4s5000", esc="esc_80", cooling="cool_duct")


def inv6():
    rows = []
    for pay in np.round(np.arange(0.0, 2.51, 0.25), 2):
        p = build_params(dict(CARGO, payload_kg=float(pay)))
        ps = performance_summary(p)
        cr = ps.get("cruise")
        stc = steady_temperatures(p, cr) if cr else None
        rows.append({"payload [kg]": pay, "mass [kg]": p["mass"], "V_stall [m/s]": ps["V_stall"],
                     "V_best_end [m/s]": ps.get("V_best_endurance"), "P_chem cruise [W]": ps.get("P_chem_cruise"),
                     "endurance [min]": ps.get("endurance_min"), "T_ESC cruise [°C]": (stc["T_esc"] - K0) if stc else None,
                     "T_motor full [°C]": ps.get("T_mot_full", np.nan) - K0})
    df = pd.DataFrame(rows)
    a, b = df.iloc[0], df.iloc[-1]
    ratio_W = b["mass [kg]"] / a["mass [kg]"]
    obs = [f"Payload 0 → {b['payload [kg]']:.1f} kg raised the mass by a factor {ratio_W:.2f}; V_stall rose from {a['V_stall [m/s]']:.1f} to "
           f"{b['V_stall [m/s]']:.1f} m/s (factor {b['V_stall [m/s]'] / a['V_stall [m/s]']:.2f}, √W predicts {ratio_W ** 0.5:.2f}).",
           f"Cruise chemical power rose from {a['P_chem cruise [W]']:.0f} to {b['P_chem cruise [W]']:.0f} W (factor "
           f"{b['P_chem cruise [W]'] / a['P_chem cruise [W]']:.2f}; W^1.5 predicts {ratio_W ** 1.5:.2f}) and endurance fell from "
           f"{a['endurance [min]']:.0f} to {b['endurance [min]']:.0f} min."]
    return df, obs


def inv7():
    rows = []
    for cool in ["cool_none", "cool_scoop", "cool_duct"]:
        p = build_params(dict(DEFAULT_BUILD, cooling=cool))
        for dT in [-20, -10, 0, 10, 20, 30, 35]:
            T_amb, _, rho = isa(0.0, dT)
            Vs = (2 * p["mass"] * 9.80665 / (rho * p["S"] * p["CLmax"])) ** 0.5
            full = drivetrain(p["P_shaft_max"], 0.9, p)
            V = 1.3 * Vs
            fl = dict(V=V, v_i=prop_state(full["P_shaft"], p["eta_prof"], V, rho, p["D_prop"])["v_i"], T_amb=T_amb, **full)
            st = steady_temperatures(p, fl)
            rows.append({"cooling": cool, "ISA dT [K]": dT, "T_amb [°C]": T_amb - K0, "rho [kg/m3]": rho,
                         "T_batt [°C]": st["T_batt"] - K0, "T_ESC [°C]": st["T_esc"] - K0, "T_motor [°C]": st["T_mot"] - K0,
                         "ESC limit [°C]": p["T_lim_e"], "tau_ESC [s]": st["tau_e"]})
    df = pd.DataFrame(rows)
    hot = df[df["ISA dT [K]"] == 35]
    n, d_ = hot[hot.cooling == "cool_none"].iloc[0], hot[hot.cooling == "cool_duct"].iloc[0]
    cold = df[(df["ISA dT [K]"] == -20) & (df.cooling == "cool_none")].iloc[0]
    obs = [f"Without a cooling inlet, the steady ESC temperature at full throttle rose from {cold['T_ESC [°C]']:.0f} °C (ISA−20) to "
           f"{n['T_ESC [°C]']:.0f} °C (ISA+35): a {n['T_ESC [°C]'] - cold['T_ESC [°C]']:.0f} K rise for a "
           f"{n['T_amb [°C]'] - cold['T_amb [°C]']:.0f} K hotter day.",
           f"On the hottest day the ducted heat sink held the ESC at {d_['T_ESC [°C]']:.0f} °C vs {n['T_ESC [°C]']:.0f} °C with no inlet "
           f"(limit {n['ESC limit [°C]']:.0f} °C).",
           f"These are steady values; the ESC time constant is ≈ {n['tau_ESC [s]']:.0f} s, so they are reached only after several minutes."]
    return df, obs


def inv8():
    """Quasi-steady climb to 100 m at 1.3 V_stall: rate of climb from excess power, lumped heating integrated in time."""
    p = build_params(DEFAULT_BUILD)
    T_amb, _, rho = isa(0.0, 0.0)
    W = p["mass"] * 9.80665
    Vs = (2 * W / (rho * p["S"] * p["CLmax"])) ** 0.5
    V = 1.3 * Vs
    lf = level_flight(p, V)
    rows = []
    for thr in [0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]:
        dtr = drivetrain(thr * p["P_shaft_max"], 0.9, p)
        T = prop_state(dtr["P_shaft"], p["eta_prof"], V, rho, p["D_prop"])["T"]
        roc = (T - lf["D"]) * V / W
        if roc <= 0.05:
            rows.append({"throttle": thr, "climb rate [m/s]": roc, "time to 100 m [s]": np.nan, "E_chem [kJ]": np.nan,
                         "I [A]": dtr["I"], "T_ESC end [°C]": np.nan, "T_batt end [°C]": np.nan})
            continue
        t_c = 100.0 / roc
        st = steady_temperatures(p, dict(V=V, v_i=prop_state(dtr["P_shaft"], p["eta_prof"], V, rho, p["D_prop"])["v_i"], T_amb=T_amb, **dtr))
        Te = st["T_esc"] - (st["T_esc"] - T_amb) * np.exp(-t_c / st["tau_e"])
        Tb = st["T_batt"] - (st["T_batt"] - T_amb) * np.exp(-t_c / st["tau_b"])
        rows.append({"throttle": thr, "climb rate [m/s]": roc, "time to 100 m [s]": t_c, "E_chem [kJ]": dtr["P_chem"] * t_c / 1e3,
                     "I [A]": dtr["I"], "T_ESC end [°C]": Te - K0, "T_batt end [°C]": Tb - K0})
    df = pd.DataFrame(rows)
    ok = df.dropna()
    best = ok.loc[ok["E_chem [kJ]"].idxmin()]
    full = ok.iloc[-1]
    obs = [f"At full throttle the climb took {full['time to 100 m [s]']:.0f} s and {full['E_chem [kJ]']:.2f} kJ; the least energy was "
           f"used at throttle {best['throttle']:.1f} ({best['E_chem [kJ]']:.2f} kJ in {best['time to 100 m [s]']:.0f} s).",
           f"Potential energy gained is m g Δh = {W * 100 / 1e3:.2f} kJ in every case; the rest is drag work during the climb "
           "and conversion losses (I²R, ESC, motor, slipstream KE).",
           f"Pack current ranged from {ok['I [A]'].min():.1f} A to {ok['I [A]'].max():.1f} A (I²R ∝ I²). Peak ESC temperature at the end of "
           f"the climb was {ok['T_ESC end [°C]'].max():.1f} °C (limit {p['T_lim_e']:.0f} °C): the climb lasts much less than the ESC "
           "time constant, so the heat capacity absorbs it."]
    return df, obs


RUNNERS = {1: inv1, 2: inv2, 3: inv3, 4: inv4, 5: inv5, 6: inv6, 7: inv7, 8: inv8}
