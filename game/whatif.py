"""
"Change one decision and re-run": re-fly a recorded flight with the same pilot inputs and one change to the
aircraft or the weather.  The whole flight is recalculated by the authoritative Python model (engine/replay.py).

Same stick and throttle inputs on a different aircraft can give a different path (a heavier aircraft climbs less
with the same inputs); the debrief says so next to the results.
"""
from __future__ import annotations

import numpy as np

from engine.aircraft import build_params
from engine.launcher import LaunchConfig, simulate_launch
from engine.replay import replay
from .catalog import CATALOG

K0 = 273.15
PART_DECISIONS = {"Battery": "battery", "Motor": "motor", "Propeller": "propeller", "ESC": "esc", "Cooling": "cooling"}
OTHER_DECISIONS = ["Payload", "Day temperature", "Cooling effectiveness"]
MAX_STEPS = 30 * 60 * 120 + 10          # the free-flight cap (30 min at 120 Hz): bounds the replay time


def apply(rec: dict, decision: str, value) -> tuple[dict, dict, str]:
    """New (build, env, label) for one decision."""
    build, env = dict(rec["build"]), dict(rec["env"])
    if decision in PART_DECISIONS:
        slot = PART_DECISIONS[decision]
        build[slot] = value
        label = f"{decision}: {CATALOG[slot][rec['build'][slot]]['name']} → {CATALOG[slot][value]['name']}"
    elif decision == "Payload":
        build["payload_kg"] = float(value)
        label = f"Payload: {float(rec['build'].get('payload_kg') or 0):.2f} → {float(value):.2f} kg"
    elif decision == "Day temperature":
        env["dT"] = float(value)
        env.pop("T_ground", None)                            # the ground/air temperature then follows the new day
        label = f"Day temperature: ISA {float(rec['env'].get('dT', 0)):+.0f} → {float(value):+.0f} K"
    elif decision == "Cooling effectiveness":
        env["cooling_factor"] = float(value)
        label = f"Cooling effectiveness: {100 * float(rec['env'].get('cooling_factor', 1.0)):.0f} → {100 * float(value):.0f} %"
    else:
        raise ValueError(f"Unknown decision {decision!r}")
    return build, env, label


def rerun(rec: dict, decision: str, value) -> dict:
    if int(rec["log"].get("steps", 0)) > MAX_STEPS:
        raise ValueError("This flight is longer than the 30-minute replay limit.")
    build, env, label = apply(rec, decision, value)
    p = build_params(build)                                  # may raise ValueError (e.g. payload over the bay limit)
    launch = dict(rec["launch"]) if rec.get("launch") else None
    note = ""
    if launch and abs(p["mass"] - rec["p"]["mass"]) > 1e-9:
        if "P_tank" in launch:                               # re-fire the same tank with the new aircraft mass
            L = simulate_launch(LaunchConfig(V_tank=launch["V_tank"], P_tank=launch["P_tank"], T_tank=launch["T_tank"],
                                             m_aircraft=p["mass"], theta_deg=launch.get("theta_deg", 10.0),
                                             stroke=launch.get("rail_len", 2.5)))
            note = f"Catapult re-fired with the same tank: {launch['v']:.1f} → {L.v_launch:.1f} m/s."
            launch["v"] = float(L.v_launch)
        else:
            note = "This flight was recorded before tank data was stored, so the original catapult speed is kept."
    rep = replay(rec["log"], p, env, rec["start"], launch, rec["mission_def"])
    return dict(label=label, p=p, rep=rep, build=build, env=env, note=note)


def summary(rep: dict, p: dict) -> dict:
    s, d = rep["state"], rep["data"]
    n = len(d["t"])
    lims = {"Battery": (s["max_Tb"] - K0, p["T_lim_b"]), "ESC": (s["max_Te"] - K0, p["T_lim_e"]), "Motor": (s["max_Tm"] - K0, p["T_lim_m"])}
    worst = min(lims, key=lambda k: lims[k][1] - lims[k][0])
    return dict(
        t=s["t"], dist=s["dist"], E_Wh=s["E_chem"] / 3600.0, max_agl=float(np.max(d["agl"])) if n else 0.0,
        soc_end=s["soc"], P_avg=(s["E_chem"] / s["t"]) if s["t"] > 0 else 0.0, crashed=bool(s["crashed"]),
        crash_reason=s.get("crash_reason", ""), landed=bool(s["landed"]), peaks=lims, worst=worst,
        margin=lims[worst][1] - lims[worst][0], first_over=dict(rep.get("first_over", {})),
        Q_total=s["Q_b"] + s["Q_e"] + s["Q_m"], E_thrust=s["E_thrust"],
    )


# rows for the comparison table: (key, label, unit, decimals, better: +1 higher is better / -1 lower is better / 0 neutral)
COMPARE_ROWS = [("E_Wh", "Battery energy used", "Wh", 2, -1), ("soc_end", "Battery left", "%", 0, +1),
                ("P_avg", "Average battery power", "W", 0, -1), ("dist", "Distance flown", "m", 0, +1),
                ("max_agl", "Highest altitude", "m", 0, 0), ("margin", "Smallest temperature margin", "K", 0, +1),
                ("Q_total", "Total heat generated", "kJ", 2, -1)]


def compare_rows(a: dict, b: dict) -> list[dict]:
    out = []
    for k, lab, unit, dec, better in COMPARE_ROWS:
        va, vb = a[k], b[k]
        if k == "soc_end":
            va, vb = 100 * va, 100 * vb
        if k == "Q_total":
            va, vb = va / 1e3, vb / 1e3
        dv = vb - va
        good = None if better == 0 or abs(dv) < 10 ** (-dec) / 2 else (dv * better > 0)
        out.append(dict(label=lab, unit=unit, dec=dec, before=va, after=vb, delta=dv, good=good))
    return out
