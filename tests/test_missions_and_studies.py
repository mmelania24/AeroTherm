"""Missions are achievable (verified by scripted flights replayed through the same path as browser flights),
Mission 2 discriminates good and bad strategies, and every investigation runs."""
import math

import pytest

from engine.aircraft import build_params
from engine.autopilot import fly
from engine.replay import replay
from game.missions import FLIGHT_MISSIONS, evaluate_flight, evaluate_lab_mission, js_mission
from investigations.studies import RUNNERS
from investigations.verify_missions import plans


@pytest.mark.parametrize("plan", plans(), ids=lambda p: f"{p[0]}-{p[1]}")
def test_flight_mission_achievable_and_replay_identical(plan):
    mid, label, build, factory = plan
    M = FLIGHT_MISSIONS[mid]
    p = build_params(build)
    s, inputs, n, _, _ = fly(p, M["env"], M["start"], factory(), M, t_max=M["time_limit"] + 1)
    rep = replay(dict(inputs=inputs, steps=n, launch_step=-1), p, M["env"], M["start"], None, M)
    for k in ("x", "y", "z", "Tb", "Te", "Tm", "soc", "E_chem"):
        assert rep["state"][k] == pytest.approx(s[k], abs=1e-9)
    ev = evaluate_flight(mid, rep, p, build)
    assert ev["success"], (mid, label, ev["rows"])
    assert 0 < ev["score"] <= 100


def test_mission2_good_strategy_succeeds_and_poor_fails():
    _, good = evaluate_lab_mission(1.0e-3, 0.92, 0.9, 760e3)
    assert good["success"] and good["score"] > 50
    _, hot = evaluate_lab_mission(1.0e-3, 0.65, 0.5, 900e3)        # inefficient compressor: discharge too hot
    assert not hot["success"] and hot["score"] == 0.0
    _, slow = evaluate_lab_mission(0.3e-3, 0.92, 0.9, 760e3)       # too slow to reach cut-off in 45 s
    assert not slow["success"]


def test_crash_is_not_success():
    M = FLIGHT_MISSIONS["M1"]
    p = build_params(plans()[0][2])
    # full throttle, full nose-down: must crash or fail
    log = dict(inputs=[[0, 1.0, 0.0, 0.0, 0.0, 0, 1, 0, 1, 1], [400, 1.0, -1.0, 0.0, 0.0, 0, 1, 0, 1, 1]], steps=1500, launch_step=-1)
    rep = replay(log, p, M["env"], M["start"], None, M)
    ev = evaluate_flight("M1", rep, p)
    assert not ev["success"] and ev["score"] == 0.0


def test_js_mission_is_json_safe():
    import json
    for M in FLIGHT_MISSIONS.values():
        json.dumps(js_mission(M))


@pytest.mark.parametrize("k", list(RUNNERS))
def test_investigation_runs(k):
    res, obs = RUNNERS[k]()
    assert len(obs) >= 2 and all(isinstance(o, str) and len(o) > 20 for o in obs)
    for v in (res if isinstance(res, tuple) else (res,)):
        assert len(v) >= 5


def test_hangar_presets_valid():
    src = open("screens/hangar.py").read()
    i = src.index("PRESETS = {"); j = src.index("\n}\n", i) + 3
    ns = {}
    exec("from game.catalog import DEFAULT_BUILD\n" + src[i:j], ns)
    for name, b in ns["PRESETS"].items():
        p = build_params(b)
        assert p["mass"] > 0 and math.isfinite(p["x_cg"]), name
