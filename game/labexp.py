"""
Experiment Lab: plain-language comparison of two Category 6 runs, the control-console mapping, and guided experiments.

Every sentence produced here is built from two real `simulate_fill` results, and each "why" sentence is emitted only
when the comparison supports it.  Example: "higher compressor efficiency needs less work for the same pressure rise"
is stated only when both runs stopped at the same cut-off pressure AND the computed electrical energy really fell.
When the conditions do not hold, a note says why the runs cannot be compared that way instead of inventing a trend.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

from engine.tank_system import FillConfig

K0 = 273.15
DAY = ("T_amb", "T_in", "T0_tank")
VENT = ("CdA_vent", "t_vent_open")
VENT_CDA = 2e-6                       # m² used when the console opens a valve that has no area set
IGNORE = ("rtol", "n_out", "method")  # numerical settings: not a physical change

# change group -> (plain label, rig components it acts on).  Component ids match components/lab/lab.js.
GROUPS = {
    "eta_s": ("compressor efficiency", ["motor", "comp"]),
    "m_dot_rated": ("air flow (motor speed)", ["motor", "comp", "ac", "tank"]),
    "eps_ac": ("aftercooler effectiveness", ["ac", "tank"]),
    "hA": ("tank wall cooling", ["tank"]),
    "P_cutoff": ("cut-off pressure", ["tank", "comp"]),
    "switch": ("pressure switch", ["tank", "comp"]),
    "day": ("day temperature", ["inlet", "comp", "ac", "tank"]),
    "vent": ("launch/vent valve", ["vent", "tank"]),
    "T_amb": ("surrounding air temperature", ["ac", "tank"]),
    "T_in": ("inlet air temperature", ["inlet", "comp"]),
    "T0_tank": ("initial tank temperature", ["tank"]),
    "P_in": ("inlet pressure", ["inlet", "comp"]),
    "P_amb": ("surrounding pressure", ["tank", "vent"]),
    "clearance": ("compressor clearance", ["comp"]),
    "dP_line": ("line pressure drop", ["comp", "ac"]),
    "eta_motor": ("drive-motor efficiency", ["motor"]),
    "V_tank": ("tank volume", ["tank"]),
    "P0_tank": ("initial tank pressure", ["tank"]),
    "Q_ext": ("external heater/cooler", ["tank"]),
    "t_fill_max": ("maximum compressor run time", ["comp"]),
    "t_end": ("simulated time", []),
    "T2_limit": ("compressor temperature limit", ["comp"]),
    "P_tank_limit": ("tank pressure rating", ["tank"]),
}


def _same(x, y) -> bool:
    if x is None or y is None:
        return x is None and y is None
    return abs(float(x) - float(y)) <= 1e-9 * max(1.0, abs(float(x)), abs(float(y)))


def _vent_open(c: dict) -> bool:
    return c.get("t_vent_open") is not None and (c.get("CdA_vent") or 0) > 0


def changed_groups(a: dict, b: dict) -> list[str]:
    """Which settings differ between two FillConfig dicts, grouped the way the console presents them."""
    diff = {k for k in a if k not in IGNORE and not _same(a[k], b.get(k))}
    out = []
    if set(DAY) <= diff and all(_same(b[k] - a[k], b["T_amb"] - a["T_amb"]) for k in DAY):
        out.append("day")
        diff -= set(DAY)
    if "P_cutoff" in diff:
        out.append("switch" if (a["P_cutoff"] is None) != (b["P_cutoff"] is None) else "P_cutoff")
        diff.discard("P_cutoff")
    if diff & set(VENT):
        if _vent_open(a) or _vent_open(b):
            out.append("vent")
        diff -= set(VENT)
    out += [k for k in GROUPS if k in diff]
    out += sorted(k for k in diff if k not in GROUPS)
    return out


def highlights(groups: list[str]) -> list[str]:
    hl = []
    for g in groups:
        for c in GROUPS.get(g, ("", []))[1]:
            if c not in hl:
                hl.append(c)
    return hl


# ------------------------------------------------------------------------------------------------ metrics
def metrics(res) -> dict:
    """Scalar results of one run used by the comparisons (SI units)."""
    s, d, c = res.summary, res.data, res.cfg
    on = np.asarray(d["comp_on"], bool)
    ran = bool(on.any())
    i_stop = int(np.where(on)[0][-1]) if ran else 0
    reached = (c["P_cutoff"] is not None and s["t_cutoff"] is not None and ran
               and s["P_max"] >= c["P_cutoff"] * (1 - 1e-6))
    mass_added = float(s["mass_added"])
    return dict(
        ran=ran, reached=reached, P_cutoff=c["P_cutoff"],
        t_run=float(d["t"][i_stop]) if ran else 0.0,
        P_max=float(s["P_max"]), P_final=float(s["P_final"]),
        P_drop=float(s["P_max"] - s["P_final"]),
        T2_max=float(np.max(d["T2"][on])) if ran else float(c["T_in"]),
        T_cut=float(d["T"][i_stop]), T_final=float(s["T_final"]),
        m_stored=float(s["m_final"] - s["m0"]), m_added=mass_added, m_vented=float(s["mass_vented"]),
        W=float(s["W_elec_total"]), J_per_g=float(s["W_elec_total"]) / (mass_added * 1e3) if mass_added > 1e-9 else 0.0,
        Pw_peak=float(np.max(d["W_elec"])) if ran else 0.0,
        Phi=float(s["Phi_final"]), r_max=float(s["P_max"] + c["dP_line"]) / c["P_in"],
        over_T2=ran and float(np.max(d["T2"][on])) > c["T2_limit"], over_P=float(s["P_max"]) > c["P_tank_limit"],
        T2_limit=c["T2_limit"], P_limit=c["P_tank_limit"],
    )


ROWS = [  # (label, key, scale, offset, unit, decimals)
    ("Compressor ran for", "t_run", 1.0, 0.0, "s", 1),
    ("Highest tank pressure", "P_max", 1e-3, 0.0, "kPa", 0),
    ("Tank pressure at the end", "P_final", 1e-3, 0.0, "kPa", 0),
    ("Air stored", "m_stored", 1e3, 0.0, "g", 2),
    ("Hottest air leaving the compressor", "T2_max", 1.0, -K0, "°C", 0),
    ("Tank temperature when the compressor stopped", "T_cut", 1.0, -K0, "°C", 1),
    ("Electrical energy used", "W", 1e-3, 0.0, "kJ", 2),
    ("Energy per gram of air", "J_per_g", 1.0, 0.0, "J/g", 0),
    ("Stored exergy (launch potential)", "Phi", 1e-3, 0.0, "kJ", 2),
]


def rows(ma: dict, mb: dict) -> list[dict]:
    out = []
    for label, k, sc, off, unit, dec in ROWS:
        a, b = ma[k] * sc + off, mb[k] * sc + off
        out.append({"Quantity": label, "Before": round(a, dec), "After": round(b, dec),
                    "Change": round(b - a, dec), "Unit": unit})
    return out


def _sgn(a: float, b: float, rel: float = 0.005, abs_: float = 0.0) -> int:
    """Sign of b − a, with a dead band (relative to the larger magnitude, plus an absolute part)."""
    d = b - a
    tol = rel * max(abs(a), abs(b)) + abs_
    return 0 if abs(d) <= tol else (1 if d > 0 else -1)


def _f(x, d=0):
    return f"{x:,.{d}f}"


def _kpa(p):
    return _f(p / 1e3)


def _c(T):
    return _f(T - K0)


def _kj(w):
    return _f(w / 1e3, 2)


def _g(m):
    return _f(m * 1e3, 1)


# ------------------------------------------------------------------------------------------------ explanations
def explain(res_a, res_b) -> dict:
    """Compare run A (before) with run B (after).  Returns groups, components to highlight, the factual table and
    explanation lines [(kind, html)] where kind is 'what', 'why', 'note' or 'warn'."""
    ca, cb = res_a.cfg, res_b.cfg
    groups = changed_groups(ca, cb)
    ma, mb = metrics(res_a), metrics(res_b)
    L: list[tuple[str, str]] = []
    same_stop = ma["reached"] and mb["reached"] and _same(ca["P_cutoff"], cb["P_cutoff"])
    no_vent = ma["m_vented"] < 1e-9 and mb["m_vented"] < 1e-9

    if not groups:
        return dict(groups=[], hl=[], rows=rows(ma, mb), lines=[], fair=True)
    if len(groups) > 1:
        names = ", ".join(GROUPS.get(g, (g,))[0] for g in groups)
        L.append(("note", f"You changed {len(groups)} settings at once ({names}). The differences below are real results, "
                          "but they cannot be pinned on any one setting. For a fair test, change one setting at a time."))
    else:
        g = groups[0]
        fn = _EXPLAIN.get(g)
        if fn:
            fn(L, ca, cb, ma, mb, same_stop, no_vent)
        else:
            L.append(("what", f"You changed the <b>{GROUPS.get(g, (g,))[0]}</b>. The table shows what the simulation "
                              "computed for both runs."))
    # limits crossed (always stated: these are facts about run B)
    if mb["over_T2"] and not ma["over_T2"]:
        L.append(("warn", f"The air leaving the compressor now goes above its {_c(mb['T2_limit'])} °C limit "
                          f"(peak {_c(mb['T2_max'])} °C)."))
    if ma["over_T2"] and not mb["over_T2"]:
        L.append(("what", f"The compressor now stays under its {_c(mb['T2_limit'])} °C limit (peak {_c(mb['T2_max'])} °C)."))
    if mb["over_P"] and not ma["over_P"] and groups != ["switch"]:     # the switch text already explains the rating
        L.append(("warn", f"The tank now goes above its {_kpa(mb['P_limit'])} kPa rating (peak {_kpa(mb['P_max'])} kPa)."))
    return dict(groups=groups, hl=highlights(groups), rows=rows(ma, mb), lines=L, fair=len(groups) == 1)


def _dir(a, b) -> int:
    return 0 if _same(a, b) else (1 if b > a else -1)


def _ex_eta(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["eta_s"], cb["eta_s"])
    word = "Raising" if d > 0 else "Lowering"
    L.append(("what", f"Compressor efficiency η {ca['eta_s']:.2f} → {cb['eta_s']:.2f}."))
    sW = _sgn(ma["W"], mb["W"])
    if same_stop:
        if sW == -d:
            L.append(("why", f"{word} the compressor efficiency {'reduced' if sW < 0 else 'increased'} the electrical energy "
                             f"needed for the same pressure rise (up to the {_kpa(cb['P_cutoff'])} kPa cut-off): "
                             f"<b>{_kj(ma['W'])} → {_kj(mb['W'])} kJ</b>. A less efficient compressor turns more of its work "
                             "into extra heating of the air instead of pressure."))
    elif abs(mb["m_added"] - ma["m_added"]) <= 0.002 * max(ma["m_added"], mb["m_added"], 1e-12) and sW == -d:
        L.append(("why", f"Both runs pushed the same {_g(mb['m_added'])} g of air in, and the {'more' if d > 0 else 'less'} "
                         f"efficient compressor needed {'less' if sW < 0 else 'more'} electrical energy to do it: "
                         f"<b>{_kj(ma['W'])} → {_kj(mb['W'])} kJ</b>."))
    if not same_stop:
        L.append(("note", "These runs did not both stop at the same cut-off pressure, so their total energy is not a "
                          "like-for-like comparison of efficiency. Turn the pressure switch on so both runs stop at the "
                          "same pressure, then compare again."))
    if _sgn(ma["r_max"], mb["r_max"], rel=0.002) == 0 and _sgn(ma["T2_max"], mb["T2_max"], 0, 0.5) == -d:
        L.append(("why", f"At the same pressure ratio the air leaves the compressor {'cooler' if d > 0 else 'hotter'}: peak "
                         f"<b>{_c(ma['T2_max'])} → {_c(mb['T2_max'])} °C</b>, because T₂ = T₁ + (T₂s − T₁)/η."))
    if same_stop and no_vent and _sgn(ma["m_stored"], mb["m_stored"], 0.002) == d:
        L.append(("why", f"That {'cooler' if d > 0 else 'hotter'} air is {'denser' if d > 0 else 'less dense'}, so the tank "
                         f"held {'slightly more' if d > 0 else 'slightly less'} air at the same pressure: "
                         f"{_g(ma['m_stored'])} → {_g(mb['m_stored'])} g."))


def _ex_mdot(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["m_dot_rated"], cb["m_dot_rated"])
    L.append(("what", f"Air flow {ca['m_dot_rated'] * 1e3:.2f} → {cb['m_dot_rated'] * 1e3:.2f} g/s. The motor's peak draw went "
                      f"{_f(ma['Pw_peak'])} → {_f(mb['Pw_peak'])} W."))
    if same_stop:
        L.append(("what", f"The tank reached the cut-off {'sooner' if mb['t_run'] < ma['t_run'] else 'later'}: "
                          f"{_f(ma['t_run'], 1)} → {_f(mb['t_run'], 1)} s."))
    if same_stop and no_vent:
        sTc = _sgn(ma["T_cut"], mb["T_cut"], 0, 0.5)
        sPf = _sgn(ma["P_final"], mb["P_final"], 0.002)
        sm = _sgn(ma["m_stored"], mb["m_stored"], 0.002)
        if sTc == d and sPf == -sTc and sm == sPf:
            L.append(("why", f"Filling {'faster' if d > 0 else 'more slowly'} left {'less' if d > 0 else 'more'} time for heat "
                             f"to escape through the tank wall, so the tank was {'hotter' if sTc > 0 else 'cooler'} when the "
                             f"compressor stopped (<b>{_f(ma['T_cut'] - K0, 1)} → {_f(mb['T_cut'] - K0, 1)} °C</b>). As it "
                             f"then cooled toward the surroundings its pressure fell, ending at {_kpa(ma['P_final'])} → "
                             f"{_kpa(mb['P_final'])} kPa: the {'faster' if d > 0 else 'slower'} fill stored "
                             f"{'less' if sm < 0 else 'more'} air ({_g(ma['m_stored'])} → {_g(mb['m_stored'])} g)."))
        elif sTc == 0 and cb["hA"] == 0 and cb["Q_ext"] == 0:
            L.append(("why", "With an insulated tank (hA = 0) no heat escapes, so the tank ends in the same state however "
                             "fast it is filled; only the time changes."))


def _ex_eps(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["eps_ac"], cb["eps_ac"])
    L.append(("what", f"Aftercooler effectiveness ε {ca['eps_ac']:.2f} → {cb['eps_ac']:.2f}."))
    if _sgn(ma["T2_max"], mb["T2_max"], 0, 0.5) == 0 and _sgn(ma["r_max"], mb["r_max"], 0.002) == 0:
        L.append(("why", f"The hottest air leaving the compressor did not change ({_c(mb['T2_max'])} °C). The aftercooler sits "
                         "after the compressor: it cools the air going into the tank, but it cannot protect the compressor."))
    if same_stop and no_vent:
        sTc = _sgn(ma["T_cut"], mb["T_cut"], 0, 0.5)
        sm = _sgn(ma["m_stored"], mb["m_stored"], 0.002)
        if sTc == -d and sm == d:
            L.append(("why", f"{'More' if d > 0 else 'Less'} cooling sent {'cooler' if d > 0 else 'hotter'} air into the tank "
                             f"(tank at cut-off <b>{_f(ma['T_cut'] - K0, 1)} → {_f(mb['T_cut'] - K0, 1)} °C</b>). Cooler air is "
                             f"denser, so the same {_kpa(cb['P_cutoff'])} kPa held {'more' if d > 0 else 'less'} air: "
                             f"<b>{_g(ma['m_stored'])} → {_g(mb['m_stored'])} g</b>."))
            if (cb["hA"] > 0 or cb["Q_ext"] != 0) and _sgn(ma["P_drop"], mb["P_drop"], 0.01) == -d:
                L.append(("why", f"Because the stored air started {'cooler' if d > 0 else 'hotter'}, it lost "
                                 f"{'less' if d > 0 else 'more'} pressure as it cooled afterwards: {_kpa(ma['P_drop'])} → "
                                 f"{_kpa(mb['P_drop'])} kPa lost after the stop."))
            if _sgn(ma["W"], mb["W"]) == sm:
                L.append(("why", f"Pushing {'more' if sm > 0 else 'less'} air in to reach the same pressure took "
                                 f"{'more' if sm > 0 else 'less'} electrical energy: {_kj(ma['W'])} → {_kj(mb['W'])} kJ."))


def _ex_hA(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["hA"], cb["hA"])
    L.append(("what", f"Tank wall cooling hA {ca['hA']:.1f} → {cb['hA']:.1f} W/K (0 = insulated)."))
    if same_stop and no_vent:
        sTc = _sgn(ma["T_cut"], mb["T_cut"], 0, 0.5)
        sm = _sgn(ma["m_stored"], mb["m_stored"], 0.002)
        if sTc == -d and sm == d:
            L.append(("why", f"{'More' if d > 0 else 'Less'} wall cooling kept the tank {'cooler' if d > 0 else 'hotter'} while "
                             f"it filled (at cut-off <b>{_f(ma['T_cut'] - K0, 1)} → {_f(mb['T_cut'] - K0, 1)} °C</b>), so the "
                             f"same {_kpa(cb['P_cutoff'])} kPa held {'more' if d > 0 else 'less'} air: "
                             f"<b>{_g(ma['m_stored'])} → {_g(mb['m_stored'])} g</b>."))
    if no_vent and cb["hA"] == 0 and cb["Q_ext"] == 0 and _sgn(mb["P_max"], mb["P_final"], 1e-4) == 0:
        L.append(("why", f"An insulated tank cannot lose heat, so after the compressor stops nothing cools it and the "
                         f"pressure stays at {_kpa(mb['P_final'])} kPa."))
    elif no_vent and _sgn(ma["P_drop"], mb["P_drop"], 0.01) != 0:
        L.append(("what", f"Pressure lost after the stop as the tank cooled: {_kpa(ma['P_drop'])} → {_kpa(mb['P_drop'])} kPa."))


def _ex_cut(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["P_cutoff"], cb["P_cutoff"])
    L.append(("what", f"Cut-off pressure {_kpa(ca['P_cutoff'])} → {_kpa(cb['P_cutoff'])} kPa."))
    if not (ma["reached"] and mb["reached"]):
        L.append(("note", "At least one run never reached its cut-off pressure (the compressor hit its time limit first), "
                          "so the runs did not stop for the same reason."))
        return
    hw, lw = ("higher", "hotter") if d > 0 else ("lower", "cooler")
    if _sgn(ma["T2_max"], mb["T2_max"], 0, 0.5) == d:
        L.append(("why", f"A {hw} cut-off means a {hw} final pressure ratio (r = {ma['r_max']:.2f} → {mb['r_max']:.2f}), so the "
                         f"air leaves the compressor {lw}: peak <b>{_c(ma['T2_max'])} → {_c(mb['T2_max'])} °C</b>."))
    if _sgn(ma["J_per_g"], mb["J_per_g"]) == d:
        L.append(("why", f"Each gram is squeezed to a {hw} pressure, so on average it costs {'more' if d > 0 else 'less'} "
                         f"energy: {_f(ma['J_per_g'])} → {_f(mb['J_per_g'])} J/g ({_kj(ma['W'])} → {_kj(mb['W'])} kJ for "
                         f"{_g(ma['m_stored'])} → {_g(mb['m_stored'])} g)."))
    if _sgn(ma["Phi"], mb["Phi"]) == d:
        L.append(("why", f"The stored exergy, the part of the tank's energy that can do launch work, went "
                         f"{'up' if d > 0 else 'down'}: {_kj(ma['Phi'])} → {_kj(mb['Phi'])} kJ."))


def _ex_switch(L, ca, cb, ma, mb, same_stop, no_vent):
    if cb["P_cutoff"] is None:
        L.append(("what", f"With the pressure switch off, nothing stopped the compressor until its {_f(cb['t_fill_max'])} s "
                          f"time limit. The tank reached <b>{_kpa(mb['P_max'])} kPa</b> (with the switch: "
                          f"{_kpa(ma['P_max'])} kPa) and the air leaving the compressor reached {_c(mb['T2_max'])} °C."))
        if mb["over_P"]:
            L.append(("why", f"That is above the tank's {_kpa(mb['P_limit'])} kPa rating. The pressure switch is a safety "
                             "device: without it the compressor keeps forcing air into a fixed volume and the pressure keeps "
                             "climbing."))
    else:
        if mb["reached"]:
            L.append(("what", f"With the pressure switch on, the compressor stopped at {_kpa(cb['P_cutoff'])} kPa after "
                              f"{_f(mb['t_run'], 1)} s (without it: {_kpa(ma['P_max'])} kPa)."))
        else:
            L.append(("what", f"The pressure switch is on, but the compressor reached its {_f(cb['t_fill_max'])} s time limit "
                              f"before the {_kpa(cb['P_cutoff'])} kPa cut-off."))


def _ex_day(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["T_amb"], cb["T_amb"])
    L.append(("what", f"Day temperature {_c(ca['T_amb'])} → {_c(cb['T_amb'])} °C (the air drawn in, the surroundings and the "
                      "tank's starting temperature all change together)."))
    if _sgn(ma["r_max"], mb["r_max"], 0.002) == 0 and _sgn(ma["T2_max"], mb["T2_max"], 0, 0.5) == d:
        L.append(("why", f"On a {'hotter' if d > 0 else 'colder'} day the air entering the compressor is "
                         f"{'warmer' if d > 0 else 'colder'}, so at the same pressure ratio it leaves "
                         f"{'hotter' if d > 0 else 'colder'}: peak <b>{_c(ma['T2_max'])} → {_c(mb['T2_max'])} °C</b> "
                         "(the temperature rise grows in proportion to the inlet temperature T₁)."))
    if same_stop and no_vent and _sgn(ma["m_stored"], mb["m_stored"], 0.002) == -d:
        L.append(("why", f"{'Warmer' if d > 0 else 'Colder'} air is {'less' if d > 0 else 'more'} dense, so the tank held "
                         f"{'less' if d > 0 else 'more'} air at the same {_kpa(cb['P_cutoff'])} kPa: "
                         f"<b>{_g(ma['m_stored'])} → {_g(mb['m_stored'])} g</b>."))
    if same_stop and _sgn(ma["W"], mb["W"], 0.01) == 0 and _sgn(ma["Phi"], mb["Phi"], 0.01) == 0:
        L.append(("why", f"The electrical energy ({_kj(ma['W'])} → {_kj(mb['W'])} kJ) and the stored exergy hardly changed. "
                         "The energy held by a tank of air depends on its pressure, not its temperature: "
                         "U = m c<sub>v</sub> T = c<sub>v</sub> P V / R. Same pressure, same stored energy."))


def _ex_vent(L, ca, cb, ma, mb, same_stop, no_vent):
    if _vent_open(cb) and not _vent_open(ca):
        L.append(("what", f"The launch/vent valve now opens at t = {_f(cb['t_vent_open'])} s: {_g(mb['m_vented'])} g of air "
                          f"escaped and the tank ended at {_kpa(mb['P_final'])} kPa."))
        if _sgn(ma["Phi"], mb["Phi"]) < 0:
            L.append(("why", f"Releasing the air releases its exergy, the tank's ability to do launch work: "
                             f"{_kj(ma['Phi'])} → {_kj(mb['Phi'])} kJ. In the real rig this valve feeds the catapult."))
    elif _vent_open(ca) and not _vent_open(cb):
        L.append(("what", f"With the valve kept closed the tank keeps its air: {_kpa(mb['P_final'])} kPa at the end "
                          f"(valve open: {_kpa(ma['P_final'])} kPa)."))
    else:
        L.append(("what", f"Valve setting changed: {_g(ma['m_vented'])} → {_g(mb['m_vented'])} g escaped."))


def _ex_volume(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["V_tank"], cb["V_tank"])
    L.append(("what", f"Tank volume {ca['V_tank'] * 1e3:.1f} → {cb['V_tank'] * 1e3:.1f} L."))
    if same_stop and no_vent and _sgn(ma["t_run"], mb["t_run"], 0.002) == d and _sgn(ma["m_stored"], mb["m_stored"], 0.002) == d:
        L.append(("why", f"A {'bigger' if d > 0 else 'smaller'} tank needs {'more' if d > 0 else 'less'} air to reach the "
                         f"same pressure ({_g(ma['m_stored'])} → {_g(mb['m_stored'])} g), so the compressor ran "
                         f"{'longer' if d > 0 else 'for less time'}: {_f(ma['t_run'], 1)} → {_f(mb['t_run'], 1)} s."))


def _ex_motor(L, ca, cb, ma, mb, same_stop, no_vent):
    d = _dir(ca["eta_motor"], cb["eta_motor"])
    L.append(("what", f"Drive-motor efficiency {ca['eta_motor']:.2f} → {cb['eta_motor']:.2f}."))
    if _sgn(ma["W"], mb["W"]) == -d and _sgn(ma["m_stored"], mb["m_stored"], 1e-6) == 0:
        L.append(("why", f"The compressor did exactly the same work on the air; only the electrical input changed "
                         f"({_kj(ma['W'])} → {_kj(mb['W'])} kJ), because Ẇ_elec = |Ẇ_c| / η_motor."))


_EXPLAIN = {"eta_s": _ex_eta, "m_dot_rated": _ex_mdot, "eps_ac": _ex_eps, "hA": _ex_hA, "P_cutoff": _ex_cut,
            "switch": _ex_switch, "day": _ex_day, "vent": _ex_vent, "V_tank": _ex_volume, "eta_motor": _ex_motor}


# ------------------------------------------------------------------------------------------------ control console
# widget key -> (group, label beginner, label engineering, (min, max, step) or None for a switch)
PANEL = {
    "lab_p_eta": ("eta_s", "Compressor quality (efficiency η)", "Isentropic efficiency η_s", (0.40, 1.00, 0.01)),
    "lab_p_mdot": ("m_dot_rated", "Motor speed: air flow [g/s]", "Mass flow rate ṁ [g/s]", (0.10, 3.00, 0.05)),
    "lab_p_eps": ("eps_ac", "Aftercooler fan (effectiveness ε)", "Aftercooler effectiveness ε", (0.0, 1.0, 0.05)),
    "lab_p_hA": ("hA", "Tank wall cooling hA [W/K] (0 = insulated)", "Wall conductance hA [W/K]", (0.0, 20.0, 0.5)),
    "lab_p_sw": ("switch", "Pressure switch (stops the compressor)", "Pressure switch (cut-off)", None),
    "lab_p_pc": ("P_cutoff", "Stop pressure [kPa]", "Cut-off pressure P_cut [kPa abs]", (150.0, 1500.0, 10.0)),
    "lab_p_day": ("day", "Day temperature [°C]", "T_amb = T₁ = T₀,tank [°C]", (-30.0, 60.0, 1.0)),
    "lab_p_vent": ("vent", "Open the launch/vent valve", "Vent valve open (C_dA, t_open)", None),
}


# number format shown on each console dial
FMT = {"lab_p_eta": "%.2f", "lab_p_mdot": "%.2f", "lab_p_eps": "%.2f", "lab_p_hA": "%.1f", "lab_p_pc": "%.0f", "lab_p_day": "%.0f"}


def _clamp(v, rng):
    lo, hi, _ = rng
    return float(min(max(v, lo), hi))


def panel_values(c: dict) -> dict:
    """Console widget values for a FillConfig dict."""
    return {
        "lab_p_eta": _clamp(round(c["eta_s"], 2), PANEL["lab_p_eta"][3]),
        "lab_p_mdot": _clamp(round(c["m_dot_rated"] * 1e3, 2), PANEL["lab_p_mdot"][3]),
        "lab_p_eps": _clamp(round(c["eps_ac"], 2), PANEL["lab_p_eps"][3]),
        "lab_p_hA": _clamp(round(c["hA"], 1), PANEL["lab_p_hA"][3]),
        "lab_p_sw": c["P_cutoff"] is not None,
        "lab_p_pc": _clamp(round((c["P_cutoff"] or 800e3) / 1e3), PANEL["lab_p_pc"][3]),
        "lab_p_day": _clamp(round(c["T_amb"] - K0), PANEL["lab_p_day"][3]),
        "lab_p_vent": _vent_open(c),
    }


def panel_overrides(key: str, vals: dict, c: dict) -> dict:
    """FillConfig overrides produced by moving console control `key` (vals = all console values, c = current config)."""
    v = vals[key]
    if key == "lab_p_eta":
        return {"eta_s": float(v)}
    if key == "lab_p_mdot":
        return {"m_dot_rated": float(v) / 1e3}
    if key == "lab_p_eps":
        return {"eps_ac": float(v)}
    if key == "lab_p_hA":
        return {"hA": float(v)}
    if key == "lab_p_sw":
        return {"P_cutoff": float(vals["lab_p_pc"]) * 1e3 if v else None}
    if key == "lab_p_pc":
        return {"P_cutoff": float(v) * 1e3} if vals["lab_p_sw"] else {}
    if key == "lab_p_day":
        return {k: float(v) + K0 for k in DAY}
    if key == "lab_p_vent":
        if not v:
            return {"CdA_vent": 0.0, "t_vent_open": None}
        t_open = c["t_vent_open"] if c["t_vent_open"] is not None else float(round(min(150.0, 0.8 * c["t_end"])))
        return {"CdA_vent": c["CdA_vent"] if c["CdA_vent"] > 0 else VENT_CDA, "t_vent_open": t_open}
    raise KeyError(key)


# ------------------------------------------------------------------------------------------------ guided experiments
UP3 = {-1: 0, 0: 1, 1: 2}


@dataclass(frozen=True)
class Experiment:
    id: str
    title: str
    question: str        # what is being investigated (plain language)
    base: dict           # FillConfig overrides for the starting rig (applied on top of the defaults)
    group: str           # the one console group the player changes
    field: str           # config key whose direction is checked
    target: dict         # overrides applied by "Make the change for me"
    instruct: str        # what to do on the console
    predict: str         # prediction question
    options: tuple       # answer options
    metric: str          # metrics() key used to decide the answer
    rel: float = 0.005   # dead band for "about the same"
    abs_: float = 0.0
    kind: str = "trend"  # "trend": options map to down/same/up; "limit": options map to within/over the tank rating


EXPERIMENTS = [
    Experiment("compressor", "Does a better compressor save energy?",
               "Two compressors fill the same tank to the same 800 kPa. One is a budget unit (η = 0.65), the other a "
               "high-efficiency unit (η = 0.85).",
               {"eta_s": 0.65}, "eta_s", "eta_s", {"eta_s": 0.85},
               "Raise <b>Compressor quality</b> from 0.65 to 0.85.",
               "To reach the same 800 kPa, how much electrical energy will the better compressor need?",
               ("Less energy", "About the same", "More energy"), "W"),
    Experiment("aftercooler", "Why cool the air before the tank?",
               "The air leaves the compressor very hot. The aftercooler can cool it before it enters the tank.",
               {"eps_ac": 0.0}, "eps_ac", "eps_ac", {"eps_ac": 0.9},
               "Turn the <b>Aftercooler fan</b> from 0 up to 0.9.",
               "With cooler air going in, how much air will the tank hold when it reaches the same 800 kPa?",
               ("Less air", "About the same", "More air"), "m_stored", 0.002),
    Experiment("fill_rate", "Fast fill or slow fill?",
               "You can fill the tank slowly (0.5 g/s) or four times faster (2.0 g/s). The compressor stops at 800 kPa "
               "either way, then the tank sits until the end of the run.",
               {"m_dot_rated": 0.5e-3}, "m_dot_rated", "m_dot_rated", {"m_dot_rated": 2.0e-3},
               "Raise <b>Motor speed</b> from 0.5 to 2.0 g/s.",
               "After the tank has sat and cooled, will the fast-filled tank's pressure be lower, the same, or higher?",
               ("Lower", "About the same", "Higher"), "P_final", 0.002),
    Experiment("wall", "Insulated or finned tank?",
               "An insulated tank (hA = 0) keeps its heat; a finned tank (hA = 10 W/K) sheds heat to the air around it.",
               {"hA": 0.0}, "hA", "hA", {"hA": 10.0},
               "Raise <b>Tank wall cooling</b> from 0 to 10 W/K.",
               "How hot will the finned tank be when the compressor stops?",
               ("Cooler", "About the same", "Hotter"), "T_cut", 0.0, 0.5),
    Experiment("hot_day", "What does a hot day do?",
               "The same rig runs on a cool 15 °C morning and a 40 °C afternoon.",
               {k: 288.15 for k in DAY}, "day", "T_amb", {k: 313.15 for k in DAY},
               "Raise <b>Day temperature</b> from 15 to 40 °C.",
               "On the hot afternoon, how hot will the air leaving the compressor get?",
               ("Cooler", "About the same", "Hotter"), "T2_max", 0.0, 0.5),
    Experiment("safety", "What does the pressure switch protect?",
               "The pressure switch stops the compressor at 800 kPa. What happens if it fails and the compressor simply "
               "runs until its timer ends?",
               {}, "switch", "P_cutoff", {"P_cutoff": None},
               "Turn the <b>Pressure switch</b> off.",
               "Without the switch, will the tank stay within its 1200 kPa rating?",
               ("Yes, it stays within its rating", "No, it goes over its rating"), "P_max", kind="limit"),
]
EXP_BY_ID = {e.id: e for e in EXPERIMENTS}


def exp_base(e: Experiment) -> dict:
    return {**asdict(FillConfig()), **e.base}


def exp_status(e: Experiment, cur: dict) -> str:
    """'ready' (rig = experiment start), 'done' (only the experiment control moved, the right way), 'wrong_dir',
    'other' (something else changed)."""
    base = exp_base(e)
    g = changed_groups(base, cur)
    if not g:
        return "ready"
    if g != [e.group]:
        return "other"
    if e.group == "switch":
        return "done" if cur["P_cutoff"] is None else "wrong_dir"
    want = _dir(base[e.field], e.target[e.field])
    return "done" if _dir(base[e.field], cur[e.field]) == want else "wrong_dir"


def exp_answer(e: Experiment, ma: dict, mb: dict) -> int:
    """Index of the correct option, decided by the two computed runs (never hard-coded)."""
    if e.kind == "limit":
        return 1 if mb["over_P"] else 0
    return UP3[_sgn(ma[e.metric], mb[e.metric], e.rel, e.abs_)]
