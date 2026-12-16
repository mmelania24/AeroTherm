"""
Mission achievability verification.

* Flight missions: each is flown in the Python flight model by the scripted autopilot (engine/autopilot.py),
  the resulting input log is replayed through engine/replay.py (the same path a browser flight takes) and
  scored by game.missions.evaluate_flight.
* Mission 2: sweep of the strategy space; reports how many strategies succeed.

Run:  PYTHONPATH=. python investigations/verify_missions.py
"""
from __future__ import annotations

import itertools
import math
import sys

from engine.aircraft import build_params
from engine.autopilot import Autopilot, fly
from engine.replay import replay
from game.catalog import DEFAULT_BUILD
from game.missions import FLIGHT_MISSIONS, evaluate_flight, evaluate_lab_mission

LAND = dict(x=0.0, z_td=-40.0, psi=0.0, V_app=11.0, gs_deg=5.0)
PRE_FINAL = dict(x=-60.0, z=260.0, h=25.0)


def _wps(rings, V, extra=()):
    from engine.terrain import height
    return [dict(x=r["x"], z=r["z"], h=r["y"] - height(r["x"], r["z"]), V=V, capture=r["r"]) for r in rings] + list(extra)


def plans():
    """(mission id, label, build, Autopilot factory)."""
    M = FLIGHT_MISSIONS
    out = [
        ("M1", "standard", DEFAULT_BUILD, lambda: Autopilot(_wps(M["M1"]["rings"], 14, [PRE_FINAL]), land=LAND, V_cruise=14)),
        ("M3", "1.0 kg trainer", dict(DEFAULT_BUILD, payload_kg=1.0),
         lambda: Autopilot(_wps(M["M3"]["rings"], 15, [PRE_FINAL]), land=dict(LAND, V_app=12.5), V_cruise=15)),
        ("M3", "2.0 kg cargo + high-lift wing", dict(DEFAULT_BUILD, fuselage="fus_cargo", wing="wing_cargo", motor="mot_pro",
                                                     battery="bat_4s5000", esc="esc_80", propeller="prop_15", payload_kg=2.0),
         lambda: Autopilot(_wps(M["M3"]["rings"], 15, [PRE_FINAL]), land=dict(LAND, V_app=12.5), V_cruise=15)),
        ("M4", "fast (22 m/s)", DEFAULT_BUILD, lambda: Autopilot(_wps(M["M4"]["rings"], 22), V_cruise=22)),
        ("M5", "full power (20 m/s)", DEFAULT_BUILD,
         lambda: Autopilot(_wps(M["M5"]["rings"], 20, [PRE_FINAL]), land=LAND, V_cruise=20)),
        ("M5", "managed (13 m/s, throttle ≤ 0.6)", DEFAULT_BUILD,
         lambda: Autopilot(_wps(M["M5"]["rings"], 13, [PRE_FINAL]), land=LAND, V_cruise=13, throttle_max=0.6)),
        ("M6", "economy (12 m/s)", DEFAULT_BUILD,
         lambda: Autopilot(_wps(M["M6"]["rings"], 12, [PRE_FINAL]), land=LAND, V_cruise=12, throttle_max=0.7)),
        ("M7", "glide", DEFAULT_BUILD, lambda: Autopilot([], land=dict(LAND, V_app=11.0), V_cruise=11, motor=False)),
    ]
    return out


def run_flight_plans(verbose=True):
    rows = []
    for mid, label, build, factory in plans():
        M = FLIGHT_MISSIONS[mid]
        p = build_params(build)
        ap = factory()
        s, inputs, n, trace, ri = fly(p, M["env"], M["start"], ap, M, t_max=M["time_limit"] + 1)
        log = dict(inputs=inputs, steps=n, launch_step=-1)
        rep = replay(log, p, M["env"], M["start"], None, M)
        ev = evaluate_flight(mid, rep, p, build)
        same = all(abs(rep["state"][k] - s[k]) < 1e-9 for k in ("x", "y", "z", "Tb", "Te", "Tm", "soc"))
        row = dict(mission=mid, plan=label, success=ev["success"], score=round(ev["score"], 1), t=round(ev["t_end"], 1),
                   rings=rep["rings_passed"], crash=rep["state"]["crash_reason"],
                   Tmax_C={k: round(rep["state"][k] - 273.15, 1) for k in ("max_Tb", "max_Te", "max_Tm")},
                   replay_identical=same, n_inputs=len(inputs))
        rows.append(row)
        if verbose:
            print(row, flush=True)
    return rows


def run_lab_sweep(verbose=True):
    ok = []
    tot = 0
    for m, eta, eps, pc in itertools.product([0.6, 0.8, 1.0, 1.3, 1.6, 2.0], [0.65, 0.75, 0.85, 0.92],
                                             [0.0, 0.5, 0.7, 0.9], [700e3, 760e3, 800e3, 850e3, 900e3]):
        _, ev = evaluate_lab_mission(m / 1e3, eta, eps, pc)
        tot += 1
        if ev["success"]:
            ok.append((m, eta, eps, pc / 1e3, round(ev["score"], 1), round(ev["W_elec"] / 1e3, 2), round(ev["P_check"] / 1e3)))
    if verbose:
        print(f"M2: {len(ok)} of {tot} strategies succeed")
        for r in sorted(ok, key=lambda r: -r[4])[:10]:
            print("   ", r)
    return ok, tot


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("all", "lab"):
        run_lab_sweep()
    if which in ("all", "flight"):
        run_flight_plans()
