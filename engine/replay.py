"""
AUTHORITATIVE REPLAY of a browser flight.

The browser logs every change of the (quantised) control inputs together with the physics-step index.
Here the same inputs are applied to engine/flight.py, step by step, from the same initial state.
Because both implementations use identical equations and the same fixed time step, the replay
reproduces the flight; any difference (floating-point library differences between JavaScript and
CPython) is reported quantitatively on the Validation and Debrief pages.
"""
from __future__ import annotations

import math

import numpy as np

from .flight import new_state, step, DT

SAMPLE_EVERY = 12   # 10 Hz, same as the browser recorder
KEYS = ["t", "x", "y", "z", "V", "agl", "vs", "psi", "th", "phi", "alpha", "throttle", "I", "V_t", "P_chem", "P_shaft",
        "T", "D", "L", "Tb", "Te", "Tm", "soc", "T_amb", "rho", "Q_batt", "Q_esc", "Q_mot", "qob", "qoe", "qom",
        "E_chem", "E_thrust", "dist", "cf"]


def initial_state(p, env, start):
    if start.get("mode") == "air":
        s = new_state(p, env, start.get("x", 0.0), start.get("z", 300.0), start.get("psi", 0.0), start.get("y", 120.0),
                      start.get("V0", 16.0), airborne=True)
    else:
        s = new_state(p, env, start.get("x", 0.0), start.get("z", -10.0), start.get("psi", 0.0))
    if start.get("mode") == "catapult":
        s["th"] = math.radians(start.get("theta_deg", 10.0))
    return s


def apply_launch(s, v, theta_deg, rail_len):
    th = math.radians(theta_deg)
    s["th"] = th
    s["vx"] = v * math.cos(th) * math.sin(s["psi"]); s["vz"] = -v * math.cos(th) * math.cos(s["psi"]); s["vy"] = v * math.sin(th)
    s["x"] += rail_len * math.cos(th) * math.sin(s["psi"]); s["z"] -= rail_len * math.cos(th) * math.cos(s["psi"])
    s["y"] += rail_len * math.sin(th) + 0.05; s["on_ground"] = False


def compact_log(log: dict) -> dict:
    """Storage form of a browser flight log for the session's flight recorder.

    The browser sends the control inputs as a list of small Python lists (one per control change) and a dict of
    sample lists.  Once the replay and the browser-vs-Python comparison are done, the samples are no longer needed,
    and the inputs are kept as one float64 array (n x 10): several times smaller in memory, and replays are
    bit-identical because every logged value is converted back exactly (see replay())."""
    out = {k: v for k, v in log.items() if k != "samples"}
    rows = log.get("inputs", [])
    if isinstance(rows, list) and rows and all(len(r) == len(rows[0]) for r in rows):
        out["inputs"] = np.asarray(rows, dtype=np.float64)
    return out


def replay(log: dict, p: dict, env: dict, start: dict, launch: dict | None = None, mission: dict | None = None):
    env = dict(env)
    s = initial_state(p, env, start)
    inputs = log.get("inputs", [])
    if isinstance(inputs, np.ndarray):          # compact storage form (compact_log): back to exact Python floats
        inputs = inputs.tolist()
    n_steps = int(log.get("steps", 0))
    launch_step = int(log.get("launch_step", -1))
    rings = [dict(r) for r in (mission or {}).get("rings", [])]
    ring_idx = 0; ring_times = []
    rec = {k: [] for k in KEYS}
    events = []
    j = 0; c = None
    first_over = {}
    for i in range(n_steps):
        if launch_step == i and launch:
            apply_launch(s, launch["v"], launch.get("theta_deg", 10.0), launch.get("rail_len", 2.5))
        while j < len(inputs) and inputs[j][0] <= i:
            r = inputs[j]
            c = dict(throttle=r[1], elevator=r[2], aileron=r[3], rudder=r[4], flaps=bool(r[5]), gear=bool(r[6]),
                     brakes=bool(r[7]), motor=bool(r[8]), assist=bool(r[9]))
            j += 1
        if c is None:
            c = dict(throttle=0.0)
        cf = env.get("cool_fail")
        if cf and s["t"] >= cf["t"] and env.get("cooling_factor") != cf["factor"]:
            env["cooling_factor"] = cf["factor"]; events.append((s["t"], "fail", "Cooling degraded"))
        out = step(s, c, p, env, DT)
        if ring_idx < len(rings):
            rr = rings[ring_idx]
            if math.dist((s["x"], s["y"], s["z"]), (rr["x"], rr["y"], rr["z"])) < rr["r"]:
                ring_times.append(s["t"]); ring_idx += 1
        for nm, T, lim in (("Battery", s["Tb"], p["T_lim_b"]), ("ESC", s["Te"], p["T_lim_e"]), ("Motor", s["Tm"], p["T_lim_m"])):
            if T - 273.15 > lim and nm not in first_over:
                first_over[nm] = s["t"]; events.append((s["t"], "limit", f"{nm} exceeded {lim} °C"))
        if (i + 1) % SAMPLE_EVERY == 0:
            row = dict(t=s["t"], x=s["x"], y=s["y"], z=s["z"], psi=s["psi"], th=s["th"], phi=s["phi"], Tb=s["Tb"], Te=s["Te"],
                       Tm=s["Tm"], soc=s["soc"], E_chem=s["E_chem"], E_thrust=s["E_thrust"], dist=s["dist"],
                       throttle=out["tau"], cf=env.get("cooling_factor", 1.0), **{k: out[k] for k in
                       ("V", "agl", "vs", "alpha", "I", "V_t", "P_chem", "P_shaft", "T", "D", "L", "T_amb", "rho", "Q_batt",
                        "Q_esc", "Q_mot", "qob", "qoe", "qom")})
            for k in KEYS:
                rec[k].append(float(row[k]))
    data = {k: np.asarray(v) for k, v in rec.items()}
    return dict(state=s, data=data, ring_times=ring_times, rings_passed=ring_idx, events=events, first_over=first_over)


def compare(js_samples: dict, py: dict) -> dict:
    """Max differences between the browser (JS) record and the Python replay at the common sample times."""
    n = min(len(js_samples.get("t", [])), len(py["data"]["t"]))
    if n == 0:
        return {}
    out = {}
    for k, unit in (("x", "m"), ("y", "m"), ("z", "m"), ("V", "m/s"), ("Tb", "K"), ("Te", "K"), ("Tm", "K"), ("soc", "-"), ("E_chem", "J")):
        a = np.asarray(js_samples[k][:n], float); b = py["data"][k][:n]
        out[k] = dict(max_abs=float(np.max(np.abs(a - b))), unit=unit, scale=float(np.max(np.abs(b)) or 1.0))
    return out
