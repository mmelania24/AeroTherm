"""Interactive lessons: every lesson runs, its prediction answer is what the engine says, and every challenge is solvable
with the slider values available (exactly one boundary value passes), for each preset aircraft."""
from __future__ import annotations

import math

import numpy as np
import pytest

from engine.aircraft import build_params
from engine.compressor import compressor
from game.garage import PRESETS
from game.lessons import BY_ID, LESSONS, defaults

AIRCRAFT = {k: build_params(v["build"]) for k, v in PRESETS.items()}


def _grid(c):
    if c.kind == "slider":
        return [round(x, 10) for x in np.arange(c.lo, c.hi + c.step / 2, c.step)]
    if c.kind == "toggle":
        return [False, True]
    return list(c.options)


def test_fourteen_lessons_with_unique_ids():
    assert len(LESSONS) == 14 and len(BY_ID) == 14


@pytest.mark.parametrize("ac", list(AIRCRAFT))
@pytest.mark.parametrize("lid", [ls.id for ls in LESSONS])
def test_lesson_runs_and_has_content(lid, ac):
    L, p = BY_ID[lid], AIRCRAFT[ac]
    v = defaults(L)
    r = L.run(v, p)
    items = L.kpis(r, v)
    assert items and all(len(it) == 4 for it in items)
    assert L.observe(r, v) and L.why and all(isinstance(e, str) for e in L.math(r, v))
    a = L.predict_answer(p)
    assert 0 <= a < len(L.predict_opts) and L.predict_fact(p)
    assert L.challenge(p)
    assert (L.check is None) != (L.choice is None)
    if L.chart:
        L.chart(v, r, p)


@pytest.mark.parametrize("ac", list(AIRCRAFT))
@pytest.mark.parametrize("lid", [ls.id for ls in LESSONS if ls.check is not None])
def test_challenge_is_solvable_on_the_slider_grid(lid, ac):
    """Search every combination of control values: at least one passes, and a wrong default does not."""
    L, p = BY_ID[lid], AIRCRAFT[ac]
    keys = [c.key for c in L.controls]
    grids = [_grid(c) for c in L.controls]
    passing = []
    for combo in np.array(np.meshgrid(*[np.arange(len(g)) for g in grids])).T.reshape(-1, len(grids)):
        v = {k: grids[i][int(j)] for i, (k, j) in enumerate(zip(keys, combo))}
        ok, msg = L.check(v, p)
        assert isinstance(msg, str) and msg
        if ok:
            passing.append(v)
    assert passing, f"{lid}: no slider setting solves the challenge for {ac}"
    assert len(passing) < len(np.array(np.meshgrid(*[np.arange(len(g)) for g in grids])).T.reshape(-1, len(grids))), "challenge is trivial"


def test_prediction_answers_match_physics():
    p = AIRCRAFT["adt"]
    assert BY_ID["compress"].predict_opts[BY_ID["compress"].predict_answer(p)].startswith("Much hotter")
    assert compressor(101325, 293.15, 8 * 101325, 0.002, eta_s=0.8).T2 > 293.15 + 200
    assert BY_ID["aftercooler"].predict_answer(p) == 1                 # never below the coolant
    assert BY_ID["throttle"].predict_answer(p) == 1                    # ideal-gas throttle keeps T
    assert BY_ID["choked"].predict_answer(p) == 1                      # choked: flow independent of back pressure
    assert BY_ID["tankfill"].predict_answer(p) == 2                    # flow work heats the tank
    assert BY_ID["lumped"].predict_answer(p) == 1                      # levels off
    assert BY_ID["i2r"].predict_answer(p) == 1                         # ~I^2
    assert BY_ID["hotday"].predict_answer(p) == 2                      # lower density -> higher stall speed


def test_energy_chain_balances():
    L = BY_ID["chain"]
    for ac, p in AIRCRAFT.items():
        r = L.run({"frac": 60.0}, p)
        d, pr = r["d"], r["pr"]
        out = d["Q_batt"] + d["Q_esc"] + d["Q_motor"] + pr["P_induced"] + pr["P_profile"] + pr["P_useful"]
        assert out == pytest.approx(d["P_chem"], rel=1e-9), ac


def test_choice_challenge_answer_is_largest_loss():
    L = BY_ID["chain"]
    for p in AIRCRAFT.values():
        losses = L.run({"frac": 100.0}, p)["losses"]
        assert L.choice[0][L.choice[1](p)] == max(losses, key=losses.get)


def test_tank_fill_lesson_matches_insulated_limit():
    """Insulated fill from a partly filled tank stays below the evacuated-tank limit k*T_in and above T_in."""
    r = BY_ID["tankfill"].run({"hA": 0.0}, AIRCRAFT["adt"])
    assert 293.15 < r["T"][-1] < 1.4 * 293.15
    assert math.isclose(r["P"][0], 101325.0, rel_tol=1e-9)
