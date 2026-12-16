"""'Change one decision and re-run': the re-run is a real recalculation (no change -> identical flight; each decision
changes the physics in the expected direction)."""
from __future__ import annotations

import pytest

from engine.aircraft import build_params
from engine.autopilot import fly
from engine.replay import replay
from game import whatif
from game.missions import FLIGHT_MISSIONS, js_mission
from investigations.verify_missions import plans


def make_record():
    mid, label, build, factory = next(pl for pl in plans() if pl[0] == "M1")
    M = FLIGHT_MISSIONS[mid]
    p = build_params(build)
    s, inputs, n, _, _ = fly(p, M["env"], M["start"], factory(), M, t_max=M["time_limit"] + 1)
    log = dict(inputs=inputs, steps=n, launch_step=-1, events=[], samples={})
    rep = replay(log, p, M["env"], M["start"], None, M)
    return dict(id=1, mission=mid, title=M["title"], reason="test", build=dict(build), env=dict(M["env"]), start=dict(M["start"]),
                launch=None, mission_def=js_mission(M), log=log, replay=rep, p=p, aircraft="test", compare={}, ev=None, t_replay=0.0)


REC = make_record()


def test_rerun_with_same_part_reproduces_the_flight():
    cur = REC["build"]["battery"]
    other = whatif.rerun(REC, "Battery", cur)
    a, b = REC["replay"]["state"], other["rep"]["state"]
    for k in ("x", "y", "z", "Tb", "Te", "Tm", "soc", "E_chem"):
        assert b[k] == pytest.approx(a[k], abs=1e-12)


def test_hot_day_raises_temperatures():
    base = whatif.summary(REC["replay"], REC["p"])
    hot = whatif.rerun(REC, "Day temperature", 30.0)
    hs = whatif.summary(hot["rep"], hot["p"])
    assert hs["peaks"]["ESC"][0] > base["peaks"]["ESC"][0] + 10
    assert hs["margin"] < base["margin"]


def test_worse_cooling_raises_temperatures():
    base = whatif.summary(REC["replay"], REC["p"])
    r = whatif.rerun(REC, "Cooling effectiveness", 0.2)
    s = whatif.summary(r["rep"], r["p"])
    assert s["peaks"]["ESC"][0] > base["peaks"]["ESC"][0]


def test_payload_adds_mass_and_energy():
    base = whatif.summary(REC["replay"], REC["p"])
    r = whatif.rerun(REC, "Payload", 0.8)
    assert r["p"]["mass"] > REC["p"]["mass"] + 0.79
    assert "Payload" in r["label"]
    s = whatif.summary(r["rep"], r["p"])
    assert s["E_Wh"] != pytest.approx(base["E_Wh"], rel=1e-6)


def test_every_part_swap_runs():
    from game.catalog import CATALOG
    for dec, slot in whatif.PART_DECISIONS.items():
        alt = next(k for k in CATALOG[slot] if k != REC["build"][slot])
        r = whatif.rerun(REC, dec, alt)
        rows = whatif.compare_rows(whatif.summary(REC["replay"], REC["p"]), whatif.summary(r["rep"], r["p"]))
        assert len(rows) == len(whatif.COMPARE_ROWS) and CATALOG[slot][alt]["name"] in r["label"]


def test_over_limit_payload_is_refused():
    with pytest.raises(ValueError):
        whatif.rerun(REC, "Payload", 99.0)


def test_compact_log_replays_identically_and_is_smaller():
    """The flight recorder stores compact_log(log): the replay must be bit-identical and the storage smaller."""
    import sys
    import numpy as np
    from engine.replay import compact_log
    log = dict(REC["log"], samples={"t": [0.1, 0.2], "x": [0.0, 1.0]})
    small = compact_log(log)
    assert "samples" not in small and isinstance(small["inputs"], np.ndarray)
    a = replay(log, REC["p"], REC["env"], REC["start"], None, REC["mission_def"])["state"]
    b = replay(small, REC["p"], REC["env"], REC["start"], None, REC["mission_def"])["state"]
    for k in ("x", "y", "z", "Tb", "Te", "Tm", "soc", "E_chem", "t"):
        assert a[k] == b[k], k                       # exact, not approximate
    list_bytes = sys.getsizeof(log["inputs"]) + sum(sys.getsizeof(r) + sum(sys.getsizeof(v) for v in r) for r in log["inputs"])
    assert small["inputs"].nbytes < list_bytes / 3
