"""
Fourteen interactive lessons: Predict -> Experiment -> Observe -> Understand -> Challenge.

Every number a lesson shows comes from the AEROTHERM engine (the same functions the Lab, the hangar and the
flight model use).  Prediction answers and challenge checks are computed from the engine too, never typed in,
so tests/test_lessons.py can verify that each "correct" answer really is what the model says.

Pure Python (no Streamlit) so it can be tested; screens/learn.py renders it.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Callable

import numpy as np
import plotly.graph_objects as go

from engine import analytic as an
from engine.aircraft import level_flight, performance_summary
from engine.atmosphere import isa
from engine.compressor import compressor
from engine.constants import CP_AIR, CV_AIR, G0, K_AIR, R_AIR
from engine.electric import drivetrain
from engine.heat_exchanger import aftercooler
from engine.launcher import LaunchConfig, simulate_launch
from engine.properties import nonflow_exergy
from engine.propeller import prop_state
from engine.valves import critical_pressure_ratio, orifice_mass_flow, throat_state, throttle
from viz.plots import line

K0 = 273.15
P_ATM = 101_325.0
T_ROOM = 293.15
M_DOT = 0.002          # kg/s compressor flow used in lessons 1-3 (a small shop compressor)


@dataclass
class Control:
    key: str
    label: str
    kind: str                      # slider | toggle | select
    lo: float = 0.0
    hi: float = 1.0
    default: Any = 0.0
    step: float = 1.0
    options: list | None = None
    fmt: str | None = None
    help: str | None = None


@dataclass
class Lesson:
    id: str
    title: str
    hook: str                                   # one-line "what am I doing"
    badge: str                                  # sssf | trans | ext | course
    predict_q: str
    predict_opts: list[str]
    predict_answer: Callable[[dict], int]       # p_ac -> index of the option the engine confirms
    predict_fact: Callable[[dict], str]         # p_ac -> the engine result behind the answer
    controls: list[Control]
    run: Callable[[dict, dict], dict]           # (values, p_ac) -> results
    kpis: Callable[[dict, dict], list]          # (results, values) -> [(label, value, unit, decimals)]
    observe: Callable[[dict, dict], str]
    why: str
    math: Callable[[dict, dict], list[str]]     # (results, values) -> LaTeX lines with live numbers
    chart: Callable[[dict, dict, dict], Any] | None
    challenge: Callable[[dict], str]            # p_ac -> challenge text
    check: Callable[[dict, dict], tuple[bool, str]] | None = None          # (values, p_ac) -> (ok, feedback)
    choice: tuple[list[str], Callable[[dict], int], Callable[[dict], str]] | None = None   # multiple-choice challenge
    link: tuple[str, str] | None = None         # (page key, label) to continue in the full tool
    extra: dict = field(default_factory=dict)


def defaults(lesson: Lesson) -> dict:
    return {c.key: c.default for c in lesson.controls}


def _edge(x, step, ok, lo, hi, direction):
    """Boundary challenge: x must satisfy ok(x) and the next slider value in `direction` must not (or not exist)."""
    if not ok(x):
        return "fail"
    nxt = round(x + direction * step, 10)
    if lo - 1e-9 <= nxt <= hi + 1e-9 and ok(nxt):
        return "more"
    return "ok"


# ================================================================================================ 1 compressor heats air
def _comp(r, eta=0.80, on=True):
    if not on:
        return compressor(P_ATM, T_ROOM, P_ATM, 0.0, eta_s=eta)
    return compressor(P_ATM, T_ROOM, r * P_ATM, M_DOT, eta_s=eta)


def _l1_run(v, p):
    c = _comp(v["r"], 0.80, v["on"])
    return dict(c=c, strip=[("Room air", c.T1, f"{c.P1 / 1e3:.0f} kPa"), ("COMPRESSOR", None, f"work in {c.W_dot_in:.0f} W"),
                            ("Air leaving", c.T2, f"{c.P2 / 1e3:.0f} kPa")])


def _l1_chart(v, r, p):
    rr = np.linspace(1, 10, 91)
    fig = line(rr, {"Exit temperature (η = 0.80)": [_comp(x).T2 - K0 for x in rr],
                    "Ideal (no losses)": [_comp(x, 1.0).T2 - K0 for x in rr]},
               "Exit temperature vs pressure ratio", "Pressure ratio P₂/P₁", "T [°C]", height=300,
               dash={"Ideal (no losses)": "dot"}, hlines=[(200, "seal limit 200 °C", "#ff6a3d")])
    if v["on"]:
        fig.add_scatter(x=[v["r"]], y=[r["c"].T2 - K0], mode="markers", marker=dict(size=12, color="#ffb020"), name="your setting")
    return fig


def _l1_check(v, p):
    if not v["on"]:
        return False, "Switch the compressor on first."
    st = _edge(v["r"], 0.5, lambda x: _comp(x).T2 <= 473.15, 1.0, 10.0, +1)
    T2 = _comp(v["r"]).T2 - K0
    if st == "fail":
        return False, f"Too hot: {T2:.0f} °C is above the 200 °C rating. Lower the pressure ratio."
    if st == "more":
        return False, f"Safe at {T2:.0f} °C, but you can squeeze harder. Try a higher ratio."
    return True, f"Right at the edge: r = {v['r']:.1f} gives {T2:.0f} °C, and r = {v['r'] + 0.5:.1f} would give {_comp(v['r'] + 0.5).T2 - K0:.0f} °C."


L1 = Lesson(
    "compress", "Why does compressed air get hot?",
    "Switch on a compressor, turn the pressure dial and watch the temperature of the air it delivers.", "sssf",
    "A compressor squeezes 20 °C room air to 8 times atmospheric pressure. The air leaving it is…",
    ["Colder than 20 °C", "About 20 °C", "Much hotter than 20 °C"],
    lambda p: 2 if _comp(8).T2 > T_ROOM + 50 else (1 if abs(_comp(8).T2 - T_ROOM) < 5 else 0),
    lambda p: f"The model gives {_comp(8).T2 - K0:.0f} °C at a pressure ratio of 8 (efficiency 0.80).",
    [Control("on", "Compressor running", "toggle", default=True),
     Control("r", "Pressure dial: P₂ / P₁", "slider", 1.0, 10.0, 2.0, 0.5, fmt="%.1f×")],
    _l1_run,
    lambda r, v: [("Air in", r["c"].T1 - K0, "°C", 0), ("Air out", r["c"].T2 - K0, "°C", 0),
                  ("Temperature rise", r["c"].T2 - r["c"].T1, "K", 0), ("Power in", r["c"].W_dot_in, "W", 0)],
    lambda r, v: ("The compressor is off: no work goes in, so the air leaves exactly as it came in." if not v["on"] else
                  f"At {v['r']:.1f}× the air leaves at **{r['c'].T2 - K0:.0f} °C**, {r['c'].T2 - r['c'].T1:.0f} K hotter than it "
                  f"came in, and the compressor needs **{r['c'].W_dot_in:.0f} W**. Turn the dial up: the temperature climbs fast."),
    "The compressor does **work on the air**. In a steady-flow device that loses no heat, that work has only one place to go: "
    "the air's enthalpy, h = c_p T. Squeezing harder takes more work per kilogram, so the air comes out hotter. It is the same "
    "reason a bicycle pump gets warm. In AeroTherm this hot air then heads for the aftercooler and the launch tank.",
    lambda r, v: [r"\text{SSSF energy: } 0 = \dot Q - \dot W + \dot m(h_1 - h_2) \;\Rightarrow\; \dot W = \dot m c_p (T_1 - T_2)\;(<0:\text{ work in})",
                  rf"T_{{2s}} = T_1 r^{{(k-1)/k}} = {T_ROOM:.2f}\,({v['r']:.1f})^{{0.2857}} = {r['c'].T2s:.1f}\ \text{{K}}",
                  rf"T_2 = T_1 + \frac{{T_{{2s}} - T_1}}{{\eta_s}} = {T_ROOM:.2f} + \frac{{{r['c'].T2s - T_ROOM:.1f}}}{{0.80}} = \boxed{{{r['c'].T2:.1f}\ \text{{K}}}}",
                  rf"\dot W = {M_DOT}\,(1004)\,({T_ROOM:.2f} - {r['c'].T2:.1f}) = \boxed{{{r['c'].W_dot:.0f}\ \text{{W}}}}"],
    _l1_chart,
    lambda p: "The launch tank's seals are rated for **200 °C** air. Find the **highest** pressure ratio that keeps the air leaving "
              "the compressor at or below 200 °C (compressor on).",
    check=_l1_check, link=("lab", "Run the full compressor in the Lab"))


# ================================================================================================ 2 efficiency
def _l2_check(v, p):
    st = _edge(v["eta"], 0.05, lambda e: _comp(8, e).W_dot_in <= 550.0, 0.5, 1.0, -1)
    W = _comp(8, v["eta"]).W_dot_in
    if st == "fail":
        return False, f"{W:.0f} W is over the 550 W motor rating: the compressor needs to waste less."
    if st == "more":
        return False, f"{W:.0f} W works, but a cheaper (less efficient) compressor would too. Lower the efficiency."
    return True, f"Yes: η = {v['eta']:.2f} needs {W:.0f} W, while η = {v['eta'] - 0.05:.2f} would need {_comp(8, v['eta'] - 0.05).W_dot_in:.0f} W."


L2 = Lesson(
    "efficiency", "Where does wasted compressor work go?",
    "Change the compressor's efficiency and see where the lost work ends up.", "sssf",
    "A worn compressor (efficiency 0.6) and a new one (0.9) both squeeze air to 8×. The worn one's exit air is…",
    ["Cooler, because it does less", "The same temperature", "Hotter"],
    lambda p: 2 if _comp(8, 0.6).T2 > _comp(8, 0.9).T2 + 1 else 1,
    lambda p: f"Worn: {_comp(8, 0.6).T2 - K0:.0f} °C and {_comp(8, 0.6).W_dot_in:.0f} W. New: {_comp(8, 0.9).T2 - K0:.0f} °C and "
              f"{_comp(8, 0.9).W_dot_in:.0f} W.",
    [Control("eta", "Isentropic efficiency η_s", "slider", 0.5, 1.0, 0.7, 0.05, fmt="%.2f")],
    lambda v, p: dict(c=_comp(8, v["eta"]), ideal=_comp(8, 1.0),
                      strip=[("Room air", T_ROOM, "101 kPa"), ("COMPRESSOR", None, f"η = {v['eta']:.2f}"),
                             ("Air leaving", _comp(8, v["eta"]).T2, "811 kPa")]),
    lambda r, v: [("Air out", r["c"].T2 - K0, "°C", 0), ("Ideal air out", r["ideal"].T2 - K0, "°C", 0),
                  ("Power in", r["c"].W_dot_in, "W", 0), ("Wasted vs ideal", r["c"].W_dot_in - r["ideal"].W_dot_in, "W", 0),
                  ("Entropy generated", r["c"].s_gen_dot, "W/K", 3)],
    lambda r, v: f"At η = {v['eta']:.2f} the compressor needs **{r['c'].W_dot_in:.0f} W** to reach the same 8× pressure that a perfect "
                 f"one reaches with {r['ideal'].W_dot_in:.0f} W. The extra {r['c'].W_dot_in - r['ideal'].W_dot_in:.0f} W did not "
                 f"disappear: it is in the air, which leaves {r['c'].T2 - r['ideal'].T2:.0f} K hotter than ideal.",
    "Friction and turbulence inside the compressor turn part of the work into extra internal energy instead of pressure. "
    "You pay for more work and get hotter air for the same pressure. **Entropy generation** measures that waste: it is zero "
    "only for the ideal machine and positive for every real one (Second Law).",
    lambda r, v: [r"\eta_s = \frac{T_{2s} - T_1}{T_2 - T_1} \;\Rightarrow\; T_2 = T_1 + \frac{T_{2s} - T_1}{\eta_s}",
                  rf"\dot W_{{in}} = \dot m c_p (T_2 - T_1) = {M_DOT}(1004)({r['c'].T2:.1f} - {T_ROOM:.2f}) = \boxed{{{r['c'].W_dot_in:.0f}\ \text{{W}}}}",
                  rf"\dot S_{{gen}} = \dot m\left[c_p\ln\frac{{T_2}}{{T_1}} - R\ln r\right] = \boxed{{{r['c'].s_gen_dot:.3f}\ \text{{W/K}}}} \ge 0"],
    lambda v, r, p: line(np.linspace(0.5, 1.0, 51), {"Power in [W]": [_comp(8, e).W_dot_in for e in np.linspace(0.5, 1.0, 51)]},
                         "Compressor power for 8× vs efficiency", "η_s", "W", height=300, hlines=[(550, "motor rating 550 W", "#ff6a3d")]),
    lambda p: "Your compressor motor is rated **550 W**. Find the **lowest** efficiency (the cheapest compressor) that still "
              "reaches 8× without exceeding 550 W.",
    check=_l2_check, link=("lab", "Change η in the Lab rig"))


# ================================================================================================ 3 aftercooler
T2_HOT = _comp(8).T2
T_COOLANT = T_ROOM


def _ac(eps):
    return aftercooler(T2_HOT, T_COOLANT, M_DOT, eps)


def _l3_check(v, p):
    st = _edge(v["eps"], 0.05, lambda e: _ac(e).T3 <= 323.15, 0.0, 1.0, -1)
    T3 = _ac(v["eps"]).T3 - K0
    if st == "fail":
        return False, f"{T3:.0f} °C is still warmer than 50 °C. More effectiveness is needed."
    if st == "more":
        return False, f"{T3:.0f} °C meets the target, but a smaller (cheaper) cooler would too. Lower ε."
    return True, f"Correct: ε = {v['eps']:.2f} gives {T3:.0f} °C; ε = {v['eps'] - 0.05:.2f} would give {_ac(v['eps'] - 0.05).T3 - K0:.0f} °C."


L3 = Lesson(
    "aftercooler", "Cooling the air: the aftercooler",
    "Hot air leaves the compressor. Size the heat exchanger that cools it before it reaches the tank.", "sssf",
    "An aftercooler with a perfect effectiveness of 1.0, cooled by 20 °C water, would cool the air to…",
    ["0 °C", "The coolant temperature, 20 °C", "Below 20 °C"],
    lambda p: 1 if abs(_ac(1.0).T3 - T_COOLANT) < 1e-9 else 0,
    lambda p: f"ε = 1 gives T₃ = {_ac(1.0).T3 - K0:.1f} °C, exactly the coolant temperature.",
    [Control("eps", "Effectiveness ε", "slider", 0.0, 1.0, 0.3, 0.05, fmt="%.2f")],
    lambda v, p: dict(a=_ac(v["eps"]), strip=[("From compressor", T2_HOT, "811 kPa"), ("AFTERCOOLER", None, f"ε = {v['eps']:.2f}"),
                                               ("To the tank", _ac(v["eps"]).T3, "811 kPa"), ("Cooling water", T_COOLANT, "")]),
    lambda r, v: [("Air in", r["a"].T2 - K0, "°C", 0), ("Air out", r["a"].T3 - K0, "°C", 0),
                  ("Heat removed", -r["a"].Q_dot, "W", 0), ("Entropy generated", r["a"].s_gen_dot, "W/K", 3)],
    lambda r, v: f"With ε = {v['eps']:.2f} the air leaves at **{r['a'].T3 - K0:.0f} °C** and {-r['a'].Q_dot:.0f} W of heat flows to "
                 "the water. Each step in ε removes the same fraction of the original temperature gap.",
    "Heat flows only from hot to cold, so the air can never be cooled below the coolant temperature. **Effectiveness ε** is "
    "the fraction of that maximum possible cooling a real heat exchanger achieves. Cooler air is denser, so the same tank "
    "holds more mass at the same pressure, and it keeps that pressure after the tank stops filling.",
    lambda r, v: [r"\varepsilon = \frac{T_2 - T_3}{T_2 - T_c} \;\Rightarrow\; T_3 = T_2 - \varepsilon (T_2 - T_c)",
                  rf"T_3 = {T2_HOT:.1f} - {v['eps']:.2f}({T2_HOT:.1f} - {T_COOLANT:.2f}) = \boxed{{{r['a'].T3:.1f}\ \text{{K}}}}",
                  rf"\dot Q = \dot m c_p (T_3 - T_2) = {M_DOT}(1004)({r['a'].T3:.1f} - {T2_HOT:.1f}) = \boxed{{{r['a'].Q_dot:.0f}\ \text{{W}}}}\;(\text{{leaves the air}})"],
    lambda v, r, p: line(np.linspace(0, 1, 21), {"Air out [°C]": [_ac(e).T3 - K0 for e in np.linspace(0, 1, 21)]},
                         "Aftercooler outlet temperature vs effectiveness", "ε", "°C", height=300,
                         hlines=[(50, "target 50 °C", "#5dff9b"), (T_COOLANT - K0, "coolant", "#6ec8ff")]),
    lambda p: "The tank should be filled with air no warmer than **50 °C**. Find the **lowest** effectiveness that does it.",
    check=_l3_check, link=("lab", "Try ε in the Lab rig"))


# ================================================================================================ 4 tank fill
V_TANK = 0.005
FILL_MDOT, FILL_T = 0.001, 30.0


def _fill(hA, t_end=FILL_T, n=121):
    t = np.linspace(0, t_end, n)
    m0 = P_ATM * V_TANK / (R_AIR * T_ROOM)
    m, T = an.fill_constant_inlet(t, m0, T_ROOM, FILL_MDOT, T_ROOM, hA=hA, T_amb=T_ROOM)
    return t, np.asarray(m), np.asarray(T)


def _l4_run(v, p):
    t, m, T = _fill(v["hA"])
    P = m * R_AIR * T / V_TANK
    return dict(t=t, m=m, T=T, P=P, strip=[("Inlet air", T_ROOM, "20 °C"), ("TANK", None, f"hA = {v['hA']:.0f} W/K"),
                                           ("Tank air at 30 s", T[-1], f"{P[-1] / 1e3:.0f} kPa")])


def _l4_check(v, p):
    ok = lambda h: _fill(h)[2][-1] <= 323.15
    st = _edge(v["hA"], 1.0, ok, 0.0, 20.0, -1)
    T = _fill(v["hA"])[2][-1] - K0
    if st == "fail":
        return False, f"The tank ends at {T:.0f} °C. It needs to lose heat faster: raise hA."
    if st == "more":
        return False, f"{T:.0f} °C works, but less cooling would too (fins cost weight). Lower hA."
    return True, f"Yes: hA = {v['hA']:.0f} W/K ends at {T:.0f} °C; {v['hA'] - 1:.0f} W/K would end at {_fill(v['hA'] - 1)[2][-1] - K0:.0f} °C."


L4 = Lesson(
    "tankfill", "Filling a tank: why does it get hot?",
    "Pump room-temperature air into a closed tank for 30 seconds and watch the tank temperature.", "trans",
    "Air at 20 °C is pumped into a well-insulated tank that starts at 20 °C. During filling the air in the tank gets…",
    ["Colder", "Stays at 20 °C", "Hotter than the incoming air"],
    lambda p: 2 if _fill(0.0)[2][-1] > T_ROOM + 5 else 1,
    lambda p: f"With no heat loss the tank reaches {_fill(0.0)[2][-1] - K0:.0f} °C after 30 s, although every kilogram entered at 20 °C.",
    [Control("hA", "Wall heat loss hA [W/K] (0 = insulated, 20 = big cooling fins)", "slider", 0.0, 20.0, 0.0, 1.0, fmt="%.0f")],
    _l4_run,
    lambda r, v: [("Final tank T", r["T"][-1] - K0, "°C", 0), ("Final pressure", r["P"][-1] / 1e3, "kPa", 0),
                  ("Mass added", (r["m"][-1] - r["m"][0]) * 1e3, "g", 1), ("Inlet air", T_ROOM - K0, "°C", 0)],
    lambda r, v: f"After 30 s the tank holds {r['m'][-1] * 1e3:.1f} g of air at **{r['T'][-1] - K0:.0f} °C** and "
                 f"**{r['P'][-1] / 1e3:.0f} kPa**. " + ("No heat escapes, so all the energy carried in stays in the gas." if v["hA"] == 0 else
                                                       f"The wall removes heat, so it is cooler than the insulated case ({_fill(0.0)[2][-1] - K0:.0f} °C)."),
    "Each kilogram that enters brings its **enthalpy** h = u + Pv: its own internal energy **plus the flow work** the incoming "
    "stream does pushing into the tank. Inside a closed tank that flow work turns into internal energy, so the gas warms "
    "up even though the inlet air is at room temperature. Filled from vacuum with no heat loss, it would reach k·T_in, "
    f"about {K_AIR * T_ROOM - K0:.0f} °C. This is a **transient** (USUF) control volume: its state changes with time.",
    lambda r, v: [r"\text{USUF energy: } \frac{d(mu)}{dt} = \dot m_i h_i - hA (T - T_{amb})",
                  r"\Rightarrow\; m c_v \frac{dT}{dt} = \dot m_i (c_p T_i - c_v T) - hA (T - T_{amb})",
                  rf"\text{{Insulated, from vacuum: }} u_2 = h_i \Rightarrow T_2 = k T_i = 1.4({T_ROOM:.2f}) = {K_AIR * T_ROOM:.0f}\ \text{{K}}",
                  rf"\text{{This run: }} T(30\,\text{{s}}) = \boxed{{{r['T'][-1]:.1f}\ \text{{K}}}},\quad P = \frac{{mRT}}{{V}} = \boxed{{{r['P'][-1] / 1e3:.0f}\ \text{{kPa}}}}"],
    lambda v, r, p: line(r["t"], {"Tank air [°C]": r["T"] - K0, "Insulated [°C]": _fill(0.0)[2] - K0}, "Tank temperature while filling",
                         "time [s]", "°C", height=300, dash={"Insulated [°C]": "dot"}, hlines=[(50, "50 °C", "#5dff9b")]),
    lambda p: "Keep the tank at or below **50 °C** at the end of the 30-second fill. Find the **smallest** wall cooling hA that does it.",
    check=_l4_check, link=("lab", "Run the full transient fill in the Lab"))


# ================================================================================================ 5 throttling valve
P_UP, T_UP = 800e3, 313.15


def _l5_check(v, p):
    s = throttle(P_UP, T_UP, v["Pe"] * 1e3)["s_gen_per_kg"] / 1e3
    if abs(s - 0.300) <= 0.006:
        return True, f"Exactly: {v['Pe']:.0f} kPa generates {s:.3f} kJ/kg·K."
    return False, f"{v['Pe']:.0f} kPa generates {s:.3f} kJ/kg·K: " + ("a bigger pressure drop is needed." if s < 0.3 else "too much, drop less pressure.")


L5 = Lesson(
    "throttle", "Throttling: pressure drops, does temperature?",
    "Turn a pressure regulator down and compare the air before and after it.", "sssf",
    "Air at 800 kPa and 40 °C passes through a pressure regulator down to 200 kPa (no heat loss). Its temperature afterwards is…",
    ["Much colder", "About 40 °C", "Hotter"],
    lambda p: 1 if abs(throttle(P_UP, T_UP, 200e3)["T_e"] - T_UP) < 1e-9 else 0,
    lambda p: f"The ideal-gas throttle gives T_e = {throttle(P_UP, T_UP, 200e3)['T_e'] - K0:.1f} °C: unchanged.",
    [Control("Pe", "Regulator outlet pressure [kPa]", "slider", 110.0, 800.0, 500.0, 10.0, fmt="%.0f")],
    lambda v, p: dict(th=throttle(P_UP, T_UP, v["Pe"] * 1e3),
                      strip=[("Tank air", T_UP, "800 kPa"), ("REGULATOR", None, "h_in = h_out"), ("Outlet air", T_UP, f"{v['Pe']:.0f} kPa")]),
    lambda r, v: [("T in", T_UP - K0, "°C", 1), ("T out", r["th"]["T_e"] - K0, "°C", 1), ("Pressure drop", 800 - v["Pe"], "kPa", 0),
                  ("Entropy generated", r["th"]["s_gen_per_kg"] / 1e3, "kJ/kg·K", 3)],
    lambda r, v: f"The pressure fell by {800 - v['Pe']:.0f} kPa, the temperature did not change at all, and "
                 f"{r['th']['s_gen_per_kg'] / 1e3:.3f} kJ/kg·K of entropy was generated.",
    "No work, no heat and a negligible change in kinetic energy mean the **enthalpy is unchanged**. For an ideal gas h depends "
    "only on temperature, so the temperature stays the same. The pressure drop is not lost energy; it is lost **ability to do "
    "work**, which shows up as entropy generation. (Real gases cool slightly: the Joule-Thomson effect, beyond this model.)",
    lambda r, v: [r"\text{SSSF, } \dot Q = 0,\ \dot W = 0,\ \Delta KE \approx 0:\quad h_e = h_i \;\Rightarrow\; T_e = T_i\ (\text{ideal gas})",
                  rf"s_{{gen}} = R \ln\frac{{P_i}}{{P_e}} = 0.287 \ln\frac{{800}}{{{v['Pe']:.0f}}} = \boxed{{{r['th']['s_gen_per_kg'] / 1e3:.3f}\ \text{{kJ/kg·K}}}}"],
    None,
    lambda p: "Find the regulator outlet pressure that generates **0.300 kJ/kg·K** of entropy (within ±0.006).",
    check=_l5_check)


# ================================================================================================ 6 choked flow
P0_N, T0_N, CDA_N = 800e3, T_ROOM, 50e-6


def _mdot(Pb):
    return float(orifice_mass_flow(P0_N, T0_N, Pb, CDA_N))


def _choked(Pb):
    return Pb / P0_N <= critical_pressure_ratio()


def _l6_check(v, p):
    st = _edge(v["Pb"], 10.0, lambda x: _choked(x * 1e3), 50.0, 790.0, +1)
    if st == "fail":
        return False, f"At {v['Pb']:.0f} kPa the flow is not choked. Lower the downstream pressure."
    if st == "more":
        return False, f"Choked at {v['Pb']:.0f} kPa, and still choked a little higher. Raise it."
    return True, f"Yes: choked at {v['Pb']:.0f} kPa; at {v['Pb'] + 10:.0f} kPa the flow is subsonic (critical {critical_pressure_ratio() * 800:.0f} kPa)."


L6 = Lesson(
    "choked", "Choked flow: the speed limit of a valve",
    "Lower the pressure after a valve and watch how much air gets through.", "sssf",
    "A tank at 800 kPa vents through a valve. Lowering the downstream pressure from 400 kPa to 100 kPa makes the flow…",
    ["Keep increasing", "Stay the same", "Decrease"],
    lambda p: 1 if abs(_mdot(100e3) - _mdot(400e3)) < 1e-9 else (0 if _mdot(100e3) > _mdot(400e3) else 2),
    lambda p: f"Both give {_mdot(100e3) * 1e3:.1f} g/s: below {critical_pressure_ratio() * 800:.0f} kPa the valve is choked.",
    [Control("Pb", "Downstream pressure [kPa]", "slider", 50.0, 790.0, 700.0, 10.0, fmt="%.0f")],
    lambda v, p: dict(m=_mdot(v["Pb"] * 1e3), th=throat_state(P0_N, T0_N, v["Pb"] * 1e3),
                      strip=[("Tank", T0_N, "800 kPa"), ("VALVE THROAT", None, ""),
                             ("Throat", throat_state(P0_N, T0_N, v["Pb"] * 1e3)["T_t"], f"{throat_state(P0_N, T0_N, v['Pb'] * 1e3)['V_t']:.0f} m/s")]),
    lambda r, v: [("Mass flow", r["m"] * 1e3, "g/s", 2), ("Throat speed", r["th"]["V_t"], "m/s", 0),
                  ("Throat temperature", r["th"]["T_t"] - K0, "°C", 0), ("Choked?", "Yes" if r["th"]["choked"] else "No", "", 0)],
    lambda r, v: (f"At {v['Pb']:.0f} kPa the throat is at the speed of sound ({r['th']['V_t']:.0f} m/s) and the flow is "
                  f"**choked at {r['m'] * 1e3:.2f} g/s**. Going lower changes nothing upstream." if r["th"]["choked"] else
                  f"At {v['Pb']:.0f} kPa the flow is subsonic: {r['m'] * 1e3:.2f} g/s. Lowering the downstream pressure still pulls more air."),
    "Gas cannot travel faster than the **speed of sound** through the narrowest point. Once the pressure ratio drops below "
    f"{critical_pressure_ratio():.3f}, the throat reaches Mach 1 and lowering the downstream pressure can no longer pull "
    "more mass through: the flow is **choked**. The gas also cools as it accelerates (h₀ = h + V²/2), which is why the "
    "catapult's launch valve and the tank vent are modelled as nozzles, not throttles.",
    lambda r, v: [r"\frac{P^*}{P_0} = \left(\frac{2}{k+1}\right)^{k/(k-1)} = " + f"{critical_pressure_ratio():.3f}",
                  r"\dot m_{choked} = C_dA\,P_0\sqrt{\frac{k}{RT_0}}\left(\frac{2}{k+1}\right)^{\frac{k+1}{2(k-1)}}"
                  + rf" = \boxed{{{_mdot(100e3) * 1e3:.2f}\ \text{{g/s}}}}",
                  rf"\text{{Energy: }} h_0 = h_t + \tfrac{{V_t^2}}{{2}} \Rightarrow V_t = \sqrt{{2c_p(T_0 - T_t)}} = {r['th']['V_t']:.0f}\ \text{{m/s}}"],
    lambda v, r, p: (lambda pb: line(pb, {"Mass flow [g/s]": [_mdot(x * 1e3) * 1e3 for x in pb]}, "Valve flow vs downstream pressure",
                                     "Downstream pressure [kPa]", "g/s", height=300,
                                     vlines=[(critical_pressure_ratio() * 800, "critical", "#ffb020"), (v["Pb"], "you", "#38c6f4")]))(np.linspace(50, 790, 75)),
    lambda p: "Find the **highest** downstream pressure (to the nearest 10 kPa) at which the valve is still choked.",
    check=_l6_check, link=("lab", "See the catapult valve in the Lab"))


# ================================================================================================ 7 exergy
def _store(P_kPa, T_C, V=V_TANK):
    P, T = P_kPa * 1e3, T_C + K0
    m = P * V / (R_AIR * T)
    phi = float(nonflow_exergy(T, P, T_ROOM, P_ATM)) * m
    dU = m * CV_AIR * (T - T_ROOM)
    return dict(m=m, phi=phi, dU=dU)


def _l7_check(v, p):
    if abs(v["T"] - 20) > 1e-9:
        return False, "Keep the air at room temperature (20 °C) for this challenge."
    st = _edge(v["P"], 25.0, lambda x: _store(x, 20)["phi"] >= 3000.0, 150.0, 1000.0, -1)
    phi = _store(v["P"], 20)["phi"]
    if st == "fail":
        return False, f"Only {phi / 1e3:.2f} kJ stored. Raise the pressure."
    if st == "more":
        return False, f"{phi / 1e3:.2f} kJ is enough, but a lower pressure (lighter tank) would do. Lower it."
    return True, f"Yes: {v['P']:.0f} kPa stores {phi / 1e3:.2f} kJ; {v['P'] - 25:.0f} kPa would store {_store(v['P'] - 25, 20)['phi'] / 1e3:.2f} kJ."


L7 = Lesson(
    "exergy", "Stored energy vs useful work",
    "Charge a 5-litre tank and compare its extra internal energy with the work it could really deliver.", "ext",
    "A 5-litre tank holds air at 800 kPa and room temperature (20 °C). Compared with the room air around it, its internal energy is…",
    ["Large, so it can do a lot of work", "No higher per kilogram, yet it can still do useful work", "No higher, so it can do no work"],
    lambda p: 1 if abs(_store(800, 20)["dU"]) < 1e-9 and _store(800, 20)["phi"] > 0 else 0,
    lambda p: f"m(u − u₀) = {_store(800, 20)['dU']:.0f} J, but the exergy is Φ = {_store(800, 20)['phi'] / 1e3:.2f} kJ.",
    [Control("P", "Tank pressure [kPa]", "slider", 150.0, 1000.0, 400.0, 25.0, fmt="%.0f"),
     Control("T", "Tank temperature [°C]", "slider", 20.0, 150.0, 20.0, 5.0, fmt="%.0f")],
    lambda v, p: _store(v["P"], v["T"]),
    lambda r, v: [("Air in tank", r["m"] * 1e3, "g", 1), ("Extra internal energy m(u−u₀)", r["dU"] / 1e3, "kJ", 2),
                  ("Useful work (exergy Φ)", r["phi"] / 1e3, "kJ", 2)],
    lambda r, v: f"The tank holds {r['m'] * 1e3:.1f} g of air with **{r['dU'] / 1e3:.2f} kJ** of internal energy above room conditions "
                 f"but **{r['phi'] / 1e3:.2f} kJ of exergy**: the most work it could ever deliver while coming into equilibrium with the room.",
    "Room-temperature compressed air has no extra internal energy per kilogram, yet it can push a piston, because it is at "
    "high pressure. **Exergy** counts the work available as the air comes into equilibrium with its surroundings. That is why "
    "AeroTherm reports exergy, not internal energy, as the energy available to the catapult. (Exergy is beyond the core "
    "AME 310 First-Law analysis and is labelled as an extension.)",
    lambda r, v: [r"\Phi = m\left[(u - u_0) + P_0(v - v_0) - T_0(s - s_0)\right]",
                  rf"m = \frac{{PV}}{{RT}} = \frac{{{v['P']:.0f}(0.005)}}{{0.287({v['T'] + K0:.2f})}} = {r['m'] * 1e3:.2f}\ \text{{g}},\qquad \Phi = \boxed{{{r['phi'] / 1e3:.2f}\ \text{{kJ}}}}"],
    lambda v, r, p: (lambda P: line(P, {"Exergy Φ [kJ]": [_store(x, v["T"])["phi"] / 1e3 for x in P],
                                        "m(u − u₀) [kJ]": [_store(x, v["T"])["dU"] / 1e3 for x in P]},
                                    f"5-litre tank at {v['T']:.0f} °C", "Tank pressure [kPa]", "kJ", height=300,
                                    hlines=[(3.0, "3 kJ", "#5dff9b")]))(np.linspace(150, 1000, 69)),
    lambda p: "The catapult needs at least **3.0 kJ** of exergy. At room temperature (20 °C), find the **lowest** tank pressure "
              "(to the nearest 25 kPa) that stores it.",
    check=_l7_check, link=("lab", "See exergy during a real fill in the Lab"))


# ================================================================================================ 8 catapult
@lru_cache(maxsize=256)
def _launch(P_kPa: float, mass: float):
    L = simulate_launch(LaunchConfig(P_tank=P_kPa * 1e3, m_aircraft=mass))
    return dict(v=L.v_launch, ok=L.ok, **{k: L.summary.get(k) for k in ("KE_aircraft", "Phi_initial", "eta_launch_energy", "W_b")})


def _vstall(p, rho=1.225):
    return math.sqrt(2 * p["mass"] * G0 / (rho * p["S"] * p["CLmax"]))


def _l8_check(v, p):
    need = 1.3 * _vstall(p)
    st = _edge(v["P"], 25.0, lambda x: _launch(x, round(p["mass"], 4))["v"] >= need, 200.0, 1000.0, -1)
    vl = _launch(v["P"], round(p["mass"], 4))["v"]
    if st == "fail":
        return False, f"{vl:.1f} m/s is below the {need:.1f} m/s needed. More pressure."
    if st == "more":
        return False, f"{vl:.1f} m/s is enough, but you can save compressor time with less pressure."
    return True, f"Yes: {v['P']:.0f} kPa launches at {vl:.1f} m/s (need {need:.1f}); {v['P'] - 25:.0f} kPa gives only {_launch(v['P'] - 25, round(p['mass'], 4))['v']:.1f} m/s."


def _l8_answer(p):
    ratio = _launch(800, round(p["mass"], 4))["v"] / _launch(400, round(p["mass"], 4))["v"]
    return 1 if ratio < 1.9 else (0 if ratio <= 2.1 else 2)


L8 = Lesson(
    "catapult", "From tank pressure to launch speed",
    "Charge the catapult tank, fire it, and see how fast your aircraft leaves the rail.", "trans",
    "Doubling the catapult tank pressure from 400 to 800 kPa makes the launch speed…",
    ["About double", "Less than double", "More than double"],
    _l8_answer,
    lambda p: f"400 kPa → {_launch(400, round(p['mass'], 4))['v']:.1f} m/s, 800 kPa → {_launch(800, round(p['mass'], 4))['v']:.1f} m/s "
              f"(ratio {_launch(800, round(p['mass'], 4))['v'] / _launch(400, round(p['mass'], 4))['v']:.2f}).",
    [Control("P", "Tank pressure at launch [kPa]", "slider", 200.0, 1000.0, 300.0, 25.0, fmt="%.0f")],
    lambda v, p: dict(L=_launch(v["P"], round(p["mass"], 4)), need=1.3 * _vstall(p)),
    lambda r, v: [("Launch speed", r["L"]["v"], "m/s", 1), ("Needed (1.3 × stall)", r["need"], "m/s", 1),
                  ("Aircraft KE", r["L"]["KE_aircraft"] or 0.0, "J", 0), ("Stored exergy Φ₁", r["L"]["Phi_initial"] or 0.0, "J", 0),
                  ("KE / Φ₁", 100 * (r["L"]["eta_launch_energy"] or 0.0), "%", 1)],
    lambda r, v: f"At {v['P']:.0f} kPa the aircraft leaves the rail at **{r['L']['v']:.1f} m/s** "
                 + ("— fast enough to fly." if r["L"]["v"] >= r["need"] else f"— below the {r['need']:.1f} m/s it needs to fly.")
                 + f" Only {100 * (r['L']['eta_launch_energy'] or 0):.0f} % of the stored exergy became the aircraft's kinetic energy.",
    "The gas expands from the tank into the launch cylinder and does **boundary work** on the shuttle. More pressure gives more "
    "work, but kinetic energy grows with **speed squared**, so speed grows more slowly than pressure. Higher pressure also "
    "wastes more: the gas cools as it expands, the valve throttles it, and part of the work just pushes back the atmosphere.",
    lambda r, v: [r"W_b = \int P\,dV \quad(\text{tank + cylinder: closed, adiabatic})",
                  r"\tfrac12 (m_{ac} + m_{sh}) V^2 = W_b - P_0\Delta V - W_{fric} - \Delta PE",
                  rf"\text{{Second law: }} KE = {r['L']['KE_aircraft'] or 0:.0f}\ \text{{J}} \le \Phi_1 = {r['L']['Phi_initial'] or 0:.0f}\ \text{{J}}"],
    lambda v, r, p: (lambda P: line(P, {"Launch speed [m/s]": [_launch(float(x), round(p["mass"], 4))["v"] for x in P]},
                                    f"Catapult launch speed ({p['mass']:.2f} kg aircraft)", "Tank pressure [kPa]", "m/s", height=300,
                                    hlines=[(r["need"], "needed to fly", "#5dff9b")]))(np.arange(200, 1001, 100)),
    lambda p: f"Your aircraft ({p['mass']:.2f} kg) must leave the rail at **≥ 1.3 × stall speed = {1.3 * _vstall(p):.1f} m/s**. "
              "Find the **lowest** tank pressure (to the nearest 25 kPa) that does it.",
    check=_l8_check, link=("lab", "Fire the full catapult in the Lab"))


# ================================================================================================ 9 battery I2R
def _dt(p, P, Ns):
    return drivetrain(P, 0.8, dict(p, Ns=Ns))


def _l9_target(p):
    return round(_dt(p, 0.6 * p["P_shaft_max"], 4)["Q_batt"], 1)


def _l9_check(v, p):
    if int(v["Ns"]) != 4:
        return False, "Use the 4-cell (4S) pack for this challenge."
    tgt = _l9_target(p)
    step = 10.0
    st = _edge(v["P"], step, lambda x: _dt(p, x, 4)["Q_batt"] <= tgt, 20.0, p["P_shaft_max"], +1)
    Q = _dt(p, v["P"], 4)["Q_batt"]
    if st == "fail":
        return False, f"{Q:.1f} W of battery heat is over {tgt} W. Less power."
    if st == "more":
        return False, f"{Q:.1f} W is within the limit, and you can fly a little harder. More power."
    return True, f"Yes: {v['P']:.0f} W gives {Q:.1f} W of heat; {v['P'] + step:.0f} W would give {_dt(p, v['P'] + step, 4)['Q_batt']:.1f} W."


L9 = Lesson(
    "i2r", "Why batteries heat up: I²R",
    "Draw power from your aircraft's battery and compare packs with 3, 4 and 6 cells in series.", "trans",
    "Doubling the power drawn from the same battery makes the heat generated inside it…",
    ["Double", "About four times bigger (or more)", "Stay the same"],
    lambda p: 1 if _dt(p, 0.5 * p["P_shaft_max"], int(p["Ns"]))["Q_batt"] / _dt(p, 0.25 * p["P_shaft_max"], int(p["Ns"]))["Q_batt"] > 3.5 else 0,
    lambda p: (lambda a, b: f"{0.25 * p['P_shaft_max']:.0f} W → {a:.2f} W of heat; {0.5 * p['P_shaft_max']:.0f} W → {b:.2f} W "
               f"(× {b / a:.1f}).")(_dt(p, 0.25 * p["P_shaft_max"], int(p["Ns"]))["Q_batt"], _dt(p, 0.5 * p["P_shaft_max"], int(p["Ns"]))["Q_batt"]),
    [Control("P", "Shaft power demanded [W]", "slider", 20.0, 500.0, 100.0, 10.0, fmt="%.0f"),
     Control("Ns", "Cells in series", "select", default=4, options=[3, 4, 6])],
    lambda v, p: dict(d=_dt(p, min(v["P"], p["P_shaft_max"]), int(v["Ns"])), capped=v["P"] > p["P_shaft_max"]),
    lambda r, v: [("Current", r["d"]["I"], "A", 1), ("Battery heat I²R", r["d"]["Q_batt"], "W", 2),
                  ("Pack voltage (open circuit)", r["d"]["V_oc"], "V", 1), ("Terminal voltage", r["d"]["V_t"], "V", 1),
                  ("Chemical power", r["d"]["P_chem"], "W", 0)],
    lambda r, v: (f"Your motor can only deliver {r['d']['P_shaft']:.0f} W; the demand was capped. " if r["capped"] else "")
                 + f"A {int(v['Ns'])}S pack supplying {r['d']['P_shaft']:.0f} W of shaft power carries **{r['d']['I']:.1f} A** and turns "
                 f"**{r['d']['Q_batt']:.2f} W** into heat inside the cells.",
    "The battery's internal resistance R turns **I²R** into heat. Power is roughly V × I, so doubling the power roughly doubles "
    "the current, and the heat goes up with the **square** of the current. A higher-voltage pack (more cells in series) delivers "
    "the same power with less current, so it usually heats less, which is why the hangar's 6S packs run cooler at full throttle.",
    lambda r, v: [r"P_t = V_{oc} I - I^2 R \;\Rightarrow\; I = \frac{V_{oc} - \sqrt{V_{oc}^2 - 4RP_t}}{2R}",
                  rf"\dot Q_{{batt}} = I^2 R = ({r['d']['I']:.2f})^2({r['d']['R_pack'] * 1e3:.1f}\times10^{{-3}}) = \boxed{{{r['d']['Q_batt']:.2f}\ \text{{W}}}}"],
    lambda v, r, p: (lambda P: line(P, {f"{n}S": [_dt(p, x, n)["Q_batt"] for x in P] for n in (3, 4, 6)},
                                    "Battery heat vs shaft power", "Shaft power [W]", "W of heat", height=300,
                                    vlines=[(min(v["P"], p["P_shaft_max"]), "you", "#38c6f4")]))(np.linspace(20, p["P_shaft_max"], 40)),
    lambda p: f"With a **4S** pack, find the **highest** shaft power (to the nearest 10 W) that keeps battery heating at or below "
              f"**{_l9_target(p)} W**.",
    check=_l9_check, link=("hangar", "Swap batteries in the Hangar"))


# ================================================================================================ 10 energy chain
def _chain(p, frac):
    P = frac * p["P_shaft_max"]
    d = drivetrain(P, 0.8, p)
    V = max(1.4 * _vstall(p), 12.0)
    pr = prop_state(d["P_shaft"], p["eta_prof"], V, 1.225, p["D_prop"])
    return dict(d=d, pr=pr, V=V, eff=pr["P_useful"] / d["P_chem"] if d["P_chem"] > 0 else 0.0,
                losses={"Battery (I²R)": d["Q_batt"], "ESC": d["Q_esc"], "Motor": d["Q_motor"],
                        "Propeller (slipstream KE + blade drag)": pr["P_induced"] + pr["P_profile"]})


def _sankey(r):
    d, pr = r["d"], r["pr"]
    lab = ["Battery chemical", "Battery terminals", "ESC out", "Motor shaft", "Thrust power T·V",
           "Heat: battery", "Heat: ESC", "Heat: motor", "Slipstream KE", "Blade drag"]
    src = [0, 0, 1, 1, 2, 2, 3, 3, 3]
    tgt = [1, 5, 2, 6, 3, 7, 4, 8, 9]
    val = [d["P_t"], d["Q_batt"], d["P_motor_in"], d["Q_esc"], d["P_shaft"], d["Q_motor"], pr["P_useful"], pr["P_induced"], pr["P_profile"]]
    col = ["#38c6f4", "#ff6a4a", "#38c6f4", "#ff6a4a", "#5dff9b", "#ff6a4a", "#ffd84a", "#9fb3c8", "#9fb3c8"]
    fig = go.Figure(go.Sankey(node=dict(label=[f"{a}" for a in lab], pad=14, thickness=14, color="#1b3a6b"),
                              link=dict(source=src, target=tgt, value=[max(x, 1e-6) for x in val], color=[c + "99" for c in col])))
    fig.update_layout(title=dict(text="Where the battery's power goes (W)", x=0.01, font=dict(size=14)), height=320)
    return fig


def _l10_answer(p):
    L = _chain(p, 1.0)["losses"]
    return list(L).index(max(L, key=L.get))


L10 = Lesson(
    "chain", "Following the energy: battery to propeller",
    "Move the throttle and follow every watt from the battery's chemistry to the thrust that moves the aircraft.", "sssf",
    "In cruise, roughly how much of the battery's chemical power ends up as useful thrust power (thrust × speed)?",
    ["More than 80 %", "Between 40 % and 80 %", "Less than 40 %"],
    lambda p: (lambda e: 0 if e > 0.8 else (1 if e >= 0.4 else 2))(_chain(p, 0.35)["eff"]),
    lambda p: f"At 35 % power and {_chain(p, 0.35)['V']:.1f} m/s the overall efficiency is {100 * _chain(p, 0.35)['eff']:.0f} %.",
    [Control("frac", "Throttle [% of maximum shaft power]", "slider", 10.0, 100.0, 35.0, 5.0, fmt="%.0f")],
    lambda v, p: _chain(p, v["frac"] / 100.0),
    lambda r, v: [("Chemical power", r["d"]["P_chem"], "W", 0), ("Shaft power", r["d"]["P_shaft"], "W", 0),
                  ("Thrust power T·V", r["pr"]["P_useful"], "W", 0), ("Overall efficiency", 100 * r["eff"], "%", 0)],
    lambda r, v: f"At {v['frac']:.0f} % throttle and {r['V']:.1f} m/s, **{100 * r['eff']:.0f} %** of the chemical power becomes thrust "
                 f"power. The biggest single loss is **{max(r['losses'], key=r['losses'].get)}** ({max(r['losses'].values()):.0f} W).",
    "Every conversion loses some energy: as heat in the battery (I²R), the ESC and the motor, and as kinetic energy left behind "
    "in the propeller's slipstream plus blade drag. The overall efficiency is the **product** of the stage efficiencies. Each "
    "box in this chain is a control volume with its own First-Law balance, and the heat terms are what Thermal Vision shows.",
    lambda r, v: [r"P_{chem} = \dot Q_{batt} + \dot Q_{ESC} + \dot Q_{motor} + P_{induced} + P_{profile} + TV",
                  rf"{r['d']['P_chem']:.1f} = {r['d']['Q_batt']:.1f} + {r['d']['Q_esc']:.1f} + {r['d']['Q_motor']:.1f} + {r['pr']['P_induced']:.1f} + {r['pr']['P_profile']:.1f} + {r['pr']['P_useful']:.1f}",
                  rf"\eta_{{overall}} = \frac{{TV}}{{V_{{oc}}I}} = \boxed{{{100 * r['eff']:.1f}\ \%}}"],
    lambda v, r, p: _sankey(r),
    lambda p: "At **full throttle**, which part of your aircraft turns the most power into waste?",
    choice=(["Battery (I²R)", "ESC", "Motor", "Propeller (slipstream KE + blade drag)"], _l10_answer,
            lambda p: ", ".join(f"{k}: {v:.0f} W" for k, v in _chain(p, 1.0)["losses"].items())),
    link=("flight", "Watch these numbers live in the flight simulator"))


# ================================================================================================ 11 propeller CV
P_PROP = 250.0


def _prop(p, D, V):
    return prop_state(P_PROP, p["eta_prof"], V, 1.225, D)


def _l11_target(p):
    return math.floor(_prop(p, 0.33, 0.0)["T"])


def _l11_check(v, p):
    if v["V"] != 0:
        return False, "Set the airspeed to 0 (aircraft standing still) for this challenge."
    tgt = _l11_target(p)
    st = _edge(round(v["D"], 2), 0.01, lambda d: _prop(p, d, 0.0)["T"] >= tgt, 0.20, 0.45, -1)
    T = _prop(p, v["D"], 0.0)["T"]
    if st == "fail":
        return False, f"{T:.1f} N is short of {tgt} N. A bigger disk."
    if st == "more":
        return False, f"{T:.1f} N is enough, but a smaller (lighter) propeller would do. Go smaller."
    return True, f"Yes: {v['D'] * 100:.0f} cm gives {T:.1f} N; {v['D'] * 100 - 1:.0f} cm gives {_prop(p, v['D'] - 0.01, 0.0)['T']:.1f} N."


L11 = Lesson(
    "prop", "The propeller is a control volume",
    "Change the propeller diameter and airspeed with the same 250 W of shaft power.", "sssf",
    "Same 250 W motor, aircraft standing still. Swapping to a bigger propeller gives…",
    ["Less thrust", "The same thrust", "More thrust"],
    lambda p: 2 if _prop(p, 0.38, 0.0)["T"] > _prop(p, 0.28, 0.0)["T"] else 0,
    lambda p: f"28 cm → {_prop(p, 0.28, 0.0)['T']:.1f} N, 38 cm → {_prop(p, 0.38, 0.0)['T']:.1f} N of static thrust.",
    [Control("D", "Propeller diameter [m]", "slider", 0.20, 0.45, 0.25, 0.01, fmt="%.2f"),
     Control("V", "Airspeed [m/s]", "slider", 0.0, 25.0, 0.0, 1.0, fmt="%.0f")],
    lambda v, p: dict(pr=_prop(p, v["D"], v["V"]),
                      strip=[("Air far ahead", T_ROOM, f"{v['V']:.0f} m/s"), ("PROPELLER DISK", None, f"{P_PROP:.0f} W"),
                             ("Slipstream", T_ROOM, f"{_prop(p, v['D'], v['V'])['V_e']:.1f} m/s")]),
    lambda r, v: [("Thrust", r["pr"]["T"], "N", 1), ("Slipstream speed V_e", r["pr"]["V_e"], "m/s", 1),
                  ("Air mass flow", r["pr"]["m_dot"], "kg/s", 2), ("Propulsive efficiency", 100 * r["pr"]["eta_prop"], "%", 0)],
    lambda r, v: f"A {v['D'] * 100:.0f} cm disk pushes **{r['pr']['m_dot']:.2f} kg/s** of air from {v['V']:.0f} to "
                 f"{r['pr']['V_e']:.1f} m/s and makes **{r['pr']['T']:.1f} N** of thrust. "
                 + ("Standing still, all the shaft power ends up as slipstream kinetic energy." if v["V"] == 0 else
                    f"{100 * r['pr']['eta_prop']:.0f} % of the shaft power becomes thrust power T·V."),
    "Treat the propeller as an SSSF control volume: air enters far ahead at the flight speed and leaves in the slipstream "
    "faster. Thrust is the **momentum** added, ṁ(V_e − V). The **kinetic energy** left in the slipstream, ½ṁ(V_e² − V²), "
    "is the price. A bigger disk moves more air with a smaller speed change, which wastes less kinetic energy for the same thrust.",
    lambda r, v: [r"T = \dot m (V_e - V_\infty),\qquad \dot m = \rho A (V_\infty + v_i)",
                  r"\eta_{prof}\,\dot W_{shaft} = \tfrac12 \dot m (V_e^2 - V_\infty^2) = T(V_\infty + v_i)",
                  rf"T = {r['pr']['m_dot']:.3f}({r['pr']['V_e']:.2f} - {v['V']:.0f}) = \boxed{{{r['pr']['T']:.2f}\ \text{{N}}}}"],
    lambda v, r, p: (lambda D: line(D * 100, {"Static thrust [N]": [_prop(p, d, 0.0)["T"] for d in D],
                                              f"Thrust at {v['V']:.0f} m/s [N]": [_prop(p, d, v["V"])["T"] for d in D]},
                                    "Thrust from 250 W vs diameter", "Diameter [cm]", "N", height=300,
                                    hlines=[(_l11_target(p), "target", "#5dff9b")]))(np.linspace(0.20, 0.45, 26)),
    lambda p: f"Standing still (airspeed 0), find the **smallest** diameter (to the nearest cm) that makes at least "
              f"**{_l11_target(p)} N** of thrust from 250 W.",
    check=_l11_check, link=("hangar", "Choose a propeller in the Hangar"))


# ================================================================================================ 12 lumped heating
T_AMB12 = 25.0


def _lump(Q, hA, mc, n=200):
    tau = mc / hA
    t = np.linspace(0, max(5 * tau, 60.0), n)
    T = an.lumped_step_response(t, T_AMB12, T_AMB12 + Q / hA, tau)
    return t, T, tau, T_AMB12 + Q / hA


def _l12_check(v, p):
    if abs(v["Q"] - 15) > 1e-9:
        return False, "Set the heat generated to 15 W for this challenge."
    st = _edge(round(v["hA"], 2), 0.05, lambda h: T_AMB12 + 15 / h <= 90.0, 0.05, 2.0, -1)
    Tss = T_AMB12 + 15 / v["hA"]
    if st == "fail":
        return False, f"It would level off at {Tss:.0f} °C, over the 90 °C limit. More cooling."
    if st == "more":
        return False, f"{Tss:.0f} °C is safe, but less cooling (a smaller scoop, less drag) would be too."
    return True, f"Yes: hA = {v['hA']:.2f} W/K levels off at {Tss:.0f} °C; {v['hA'] - 0.05:.2f} W/K would reach {T_AMB12 + 15 / (v['hA'] - 0.05):.0f} °C."


L12 = Lesson(
    "lumped", "Why parts warm up, then level off",
    "Give a component a steady heat load and watch its temperature over time.", "trans",
    "An ESC turns 10 W into heat, continuously, in moving air. Its temperature will…",
    ["Rise forever", "Rise, then level off", "Stay at the air temperature"],
    lambda p: 1 if math.isfinite(_lump(10, 0.5, 120)[3]) and _lump(10, 0.5, 120)[1][-1] < _lump(10, 0.5, 120)[3] + 1e-6 else 0,
    lambda p: f"With hA = 0.5 W/K it levels off at {_lump(10, 0.5, 120)[3]:.0f} °C (time constant {_lump(10, 0.5, 120)[2]:.0f} s).",
    [Control("Q", "Heat generated Q̇ [W]", "slider", 0.0, 40.0, 10.0, 1.0, fmt="%.0f"),
     Control("hA", "Cooling hA [W/K]", "slider", 0.05, 2.0, 0.5, 0.05, fmt="%.2f"),
     Control("mc", "Thermal mass m·c [J/K]", "slider", 20.0, 400.0, 120.0, 10.0, fmt="%.0f")],
    lambda v, p: dict(zip(("t", "T", "tau", "Tss"), _lump(v["Q"], v["hA"], v["mc"]))),
    lambda r, v: [("Levels off at", r["Tss"], "°C", 0), ("Time constant τ", r["tau"], "s", 0),
                  ("After 60 s", float(np.interp(60, r["t"], r["T"])), "°C", 0)],
    lambda r, v: f"The part heads for **{r['Tss']:.0f} °C** and gets 63 % of the way there in **τ = {r['tau']:.0f} s**. "
                 "More cooling lowers where it levels off; more thermal mass only slows the climb.",
    "The hotter the part gets, the faster it sheds heat to the air, **hA(T − T∞)**. It levels off when the heat going out equals "
    "the heat generated. The **time constant** τ = mc/hA says how fast it gets there. This is the same equation as the course's "
    "well-stirred tank, and AeroTherm uses it for the battery, ESC and motor: Thermal Vision colours are this temperature.",
    lambda r, v: [r"mc\frac{dT}{dt} = \dot Q - hA(T - T_\infty)",
                  rf"T(t) = T_\infty + \frac{{\dot Q}}{{hA}}\left(1 - e^{{-t/\tau}}\right),\quad \tau = \frac{{mc}}{{hA}} = \frac{{{v['mc']:.0f}}}{{{v['hA']:.2f}}} = \boxed{{{r['tau']:.0f}\ \text{{s}}}}",
                  rf"T_{{ss}} = {T_AMB12:.0f} + \frac{{{v['Q']:.0f}}}{{{v['hA']:.2f}}} = \boxed{{{r['Tss']:.1f}\ ^\circ\text{{C}}}}"],
    lambda v, r, p: line(r["t"], {"Component temperature [°C]": r["T"]}, "Lumped heating", "time [s]", "°C", height=300,
                         hlines=[(90, "limit 90 °C", "#ff6a3d"), (r["Tss"], "levels off", "#9fb3c8")]),
    lambda p: "An ESC makes **15 W** of heat and must stay at or below **90 °C** on a 25 °C day. Set Q̇ = 15 W and find the "
              "**smallest** cooling hA (to the nearest 0.05 W/K) that keeps its final temperature within the limit.",
    check=_l12_check, link=("flight", "See component heating in flight (Thermal Vision)"))


# ================================================================================================ 13 speed vs energy per km
def _lf(p, V):
    return level_flight(p, V)


def _grid13(p):
    return np.arange(math.ceil(2 * 1.1 * _vstall(p)) / 2, 30.01, 0.5)


def _whkm(p, V):
    f = _lf(p, V)
    return f["P_chem"] / V / 3.6 if f["feasible"] else None          # W / (m/s) = J/m;  /3.6 -> Wh/km


def _emin(p):
    vals = [(_whkm(p, V), V) for V in _grid13(p) if _whkm(p, V) is not None]
    return min(vals)


def _l13_answer(p):
    vals = [(V, _whkm(p, V)) for V in _grid13(p) if _whkm(p, V) is not None]
    Em = _emin(p)[0]
    slow, fast = vals[0][1], vals[-1][1]
    if Em < 0.98 * slow and Em < 0.98 * fast:
        return 1
    return 0 if slow <= fast else 2


def _l13_check(v, p):
    if v["V"] < 1.1 * _vstall(p) or _whkm(p, v["V"]) is None:
        return False, "That speed is too close to the stall (or beyond the motor). Pick a safe cruise speed."
    E, (Em, Vm) = _whkm(p, v["V"]), _emin(p)
    if E <= 1.01 * Em:
        return True, f"Yes: {v['V']:.1f} m/s costs {E:.2f} Wh/km, within 1 % of the minimum ({Em:.2f} Wh/km at {Vm:.1f} m/s)."
    return False, f"{E:.2f} Wh/km. The minimum is lower: try " + ("slower." if v["V"] > Vm else "faster.")


L13 = Lesson(
    "speed", "Fast or slow: the cheapest way to cover distance",
    "Choose a cruise speed for your aircraft and see the battery energy each kilometre costs.", "ext",
    "To fly 1 km using the least battery energy, your aircraft should fly…",
    ["As slowly as it safely can", "At a medium speed", "As fast as it can"],
    _l13_answer,
    lambda p: (lambda g: f"{g[0]:.1f} m/s: {_whkm(p, g[0]):.2f} Wh/km · best {_emin(p)[1]:.1f} m/s: {_emin(p)[0]:.2f} Wh/km · "
               f"{g[-1]:.1f} m/s: {_whkm(p, g[-1]):.2f} Wh/km")([V for V in _grid13(p) if _whkm(p, V) is not None]),
    [Control("V", "Cruise speed [m/s]", "slider", 6.0, 30.0, 24.0, 0.5, fmt="%.1f")],
    lambda v, p: dict(f=_lf(p, v["V"]), Vs=_vstall(p), CLmax=p["CLmax"], E=_whkm(p, v["V"])),
    lambda r, v: [("Battery power", r["f"]["P_chem"] if r["f"]["feasible"] else float("nan"), "W", 0),
                  ("Energy per km", r["E"] if r["E"] is not None else float("nan"), "Wh/km", 2),
                  ("Drag", r["f"]["D"], "N", 2), ("Lift / drag", r["f"]["L_over_D"], "", 1), ("Stall speed", r["Vs"], "m/s", 1)],
    lambda r, v: (f"**Not possible:** at {v['V']:.1f} m/s the wing would need C_L = {r['f']['CL']:.2f} (maximum "
                  f"{r['CLmax']:.2f}) or more power than the motor has. Fly faster." if not r["f"]["feasible"] else
                  f"At {v['V']:.1f} m/s the aircraft needs **{r['f']['P_chem']:.0f} W** from the battery, so each kilometre costs "
                  f"**{r['E']:.2f} Wh** (drag {r['f']['D']:.2f} N, L/D {r['f']['L_over_D']:.1f})."),
    "Drag has two parts. **Parasite drag** (skin friction, landing gear) grows with V². **Induced drag**, the price of making "
    "lift, shrinks as you speed up. Flying slowly takes little power per second but you are in the air longer for each "
    "kilometre; flying fast covers ground quickly but parasite drag explodes. Energy per kilometre is power ÷ speed, and it "
    "has a **minimum at a medium speed**, close to the speed of the best lift-to-drag ratio.",
    lambda r, v: [r"D = \tfrac12\rho V^2 S\left(C_{D0} + \frac{C_L^2}{\pi e AR}\right),\qquad C_L = \frac{W}{\tfrac12\rho V^2 S}",
                  r"\frac{E}{\text{distance}} = \frac{P_{chem}}{V}\cdot\frac{1000\ \text{m/km}}{3600\ \text{J/Wh}}"
                  + (rf" = \frac{{{r['f']['P_chem']:.1f}}}{{{v['V']:.1f}}}\cdot\frac{{1000}}{{3600}} = \boxed{{{r['E']:.2f}\ \text{{Wh/km}}}}" if r["E"] else "")],
    lambda v, r, p: (lambda V: line(V, {"Energy per km [Wh/km]": [_whkm(p, x) for x in V]},
                                    "Battery energy per kilometre vs cruise speed", "Cruise speed [m/s]", "Wh/km", height=300,
                                    vlines=[(v["V"], "you", "#38c6f4")]))(_grid13(p)),
    lambda p: "Find the cruise speed (to the nearest 0.5 m/s) that uses the **least battery energy per kilometre**: the longest range.",
    check=_l13_check, link=("flight", "Try it in Free Flight"))


# ================================================================================================ 14 hot day / altitude
def _vs_at(p, h, dT):
    return _vstall(p, isa(h, dT)[2])


def _l14_target(p):
    return round(1.08 * _vs_at(p, 0.0, 0.0), 1)


def _l14_check(v, p):
    if v["dT"] != 20:
        return False, "Set the day to ISA +20 K (a hot day) for this challenge."
    tgt = _l14_target(p)
    st = _edge(v["h"], 250.0, lambda h: _vs_at(p, h, 20.0) < tgt, 0.0, 3000.0, +1)
    Vs = _vs_at(p, v["h"], 20.0)
    if st == "fail":
        return False, f"Stall speed {Vs:.2f} m/s is not under {tgt} m/s. Lower altitude."
    if st == "more":
        return False, f"{Vs:.2f} m/s is under {tgt}, and you can go higher."
    return True, f"Yes: at {v['h']:.0f} m the stall speed is {Vs:.2f} m/s; at {v['h'] + 250:.0f} m it would be {_vs_at(p, v['h'] + 250, 20.0):.2f} m/s."


def _l14_run(v, p):
    T, P, rho = isa(v["h"], v["dT"])
    ps = performance_summary(p, v["h"], v["dT"])
    marg = [(nm, p[lim] - (ps.get(k, K0) - K0)) for nm, k, lim in (("Battery", "T_batt_cruise", "T_lim_b"), ("ESC", "T_esc_cruise", "T_lim_e"),
                                                                    ("Motor", "T_mot_cruise", "T_lim_m")) if ps.get(k)]
    worst = min(marg, key=lambda x: x[1]) if marg else ("—", float("nan"))
    return dict(T=T, P=P, rho=rho, ps=ps, worst=worst)


L14 = Lesson(
    "hotday", "Hot days and high airfields",
    "Change the weather and the airfield altitude and see what happens to your aircraft.", "ext",
    "On a hot day (+30 K warmer than standard) compared with a standard day, your aircraft's stall speed is…",
    ["Lower", "The same", "Higher"],
    lambda p: 2 if _vs_at(p, 0, 30) > _vs_at(p, 0, 0) + 1e-6 else 1,
    lambda p: f"Standard day: {_vs_at(p, 0, 0):.2f} m/s; +30 K: {_vs_at(p, 0, 30):.2f} m/s.",
    [Control("dT", "Day temperature vs standard (ISA ΔT) [K]", "slider", -20.0, 35.0, 0.0, 5.0, fmt="%+.0f"),
     Control("h", "Airfield altitude [m]", "slider", 0.0, 3000.0, 0.0, 250.0, fmt="%.0f")],
    _l14_run,
    lambda r, v: [("Air temperature", r["T"] - K0, "°C", 1), ("Air density ρ", r["rho"], "kg/m³", 3),
                  ("Stall speed", r["ps"]["V_stall"], "m/s", 2), ("Cruise power", r["ps"].get("P_chem_cruise") or float("nan"), "W", 0),
                  (f"Margin ({r['worst'][0]})", r["worst"][1], "K", 0)],
    lambda r, v: f"Air at {r['T'] - K0:.0f} °C and {r['P'] / 1e3:.0f} kPa has density **{r['rho']:.3f} kg/m³**. The stall speed is "
                 f"**{r['ps']['V_stall']:.2f} m/s**, and in cruise the part closest to its limit is the {r['worst'][0]} "
                 f"({r['worst'][1]:.0f} K of margin).",
    "Hot or thin air is **less dense** (ρ = P/RT). The wing needs more speed to make the same lift, so the stall speed and the "
    "power needed go up. The cooling air is hotter too, so every component settles at a higher temperature for the same "
    "heat load (T_ss = T_air + Q̇/hA). That is why the Desert Heat mission is hard on the ESC.",
    lambda r, v: [rf"\rho = \frac{{P}}{{RT}} = \frac{{{r['P']:.0f}}}{{287({r['T']:.1f})}} = \boxed{{{r['rho']:.3f}\ \text{{kg/m}}^3}}",
                  rf"V_{{stall}} = \sqrt{{\frac{{2W}}{{\rho S C_{{L,max}}}}}} = \boxed{{{r['ps']['V_stall']:.2f}\ \text{{m/s}}}}"],
    lambda v, r, p: (lambda H: line(H, {f"ISA {d:+.0f} K": [_vs_at(p, h, d) for h in H] for d in (0.0, 20.0, v["dT"])},
                                    "Stall speed vs altitude", "Altitude [m]", "m/s", height=300,
                                    hlines=[(_l14_target(p), "target", "#5dff9b")]))(np.arange(0, 3001, 250)),
    lambda p: f"On a hot day (**ISA +20 K**), find the **highest** airfield altitude (to the nearest 250 m) where your stall speed "
              f"stays under **{_l14_target(p)} m/s**.",
    check=_l14_check, link=("missions", "Fly the Desert Heat mission"))


LESSONS: list[Lesson] = [L1, L2, L3, L4, L5, L6, L7, L8, L9, L10, L11, L12, L13, L14]
BY_ID = {ls.id: ls for ls in LESSONS}
