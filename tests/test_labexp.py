"""Experiment Lab comparisons and guided experiments: every explanation must be backed by two real runs."""
from dataclasses import asdict
from functools import lru_cache
import json

import pytest

from engine.tank_system import FillConfig, simulate_fill
from game import labexp as LX


@lru_cache(maxsize=None)
def _run(cfg_json: str):
    return simulate_fill(FillConfig(**json.loads(cfg_json)))


def run(**over):
    return _run(json.dumps({**asdict(FillConfig()), **over}, sort_keys=True))


def kinds(ex, kind):
    return [t for k, t in ex["lines"] if k == kind]


# ------------------------------------------------------------------------------------------------ grouping
def test_changed_groups_console_grouping():
    a = asdict(FillConfig())
    assert LX.changed_groups(a, dict(a)) == []
    b = {**a, **{k: 313.15 for k in LX.DAY}}
    assert LX.changed_groups(a, b) == ["day"]
    assert LX.changed_groups(a, {**a, "T_amb": 313.15}) == ["T_amb"]          # one temperature alone is not "day"
    assert LX.changed_groups(a, {**a, "P_cutoff": None}) == ["switch"]
    assert LX.changed_groups(a, {**a, "P_cutoff": 900e3}) == ["P_cutoff"]
    assert LX.changed_groups(a, {**a, "CdA_vent": 2e-6, "t_vent_open": 150.0}) == ["vent"]
    assert LX.changed_groups(a, {**a, "CdA_vent": 2e-6}) == []                 # area without an opening time: no change
    assert LX.changed_groups(a, {**a, "rtol": 1e-8}) == []                     # numerical settings are not physics
    assert set(LX.changed_groups(a, {**a, "eta_s": 0.8, "hA": 3.0})) == {"eta_s", "hA"}


def test_highlights_cover_changed_components():
    assert LX.highlights(["eps_ac"]) == ["ac", "tank"]
    assert LX.highlights(["vent", "hA"]) == ["vent", "tank"]
    assert set(LX.highlights(["day"])) == {"inlet", "comp", "ac", "tank"}


def test_console_roundtrip_is_no_change():
    c = asdict(FillConfig())
    vals = LX.panel_values(c)
    for key in LX.PANEL:
        new = {**c, **LX.panel_overrides(key, vals, c)}
        assert LX.changed_groups(c, new) == [], key


def test_console_controls_map_to_their_group():
    c = asdict(FillConfig())
    vals = LX.panel_values(c)
    moved = {"lab_p_eta": 0.9, "lab_p_mdot": 2.0, "lab_p_eps": 0.2, "lab_p_hA": 5.0, "lab_p_sw": False,
             "lab_p_pc": 900.0, "lab_p_day": 35.0, "lab_p_vent": True}
    for key, v in moved.items():
        new = {**c, **LX.panel_overrides(key, {**vals, key: v}, c)}
        assert LX.changed_groups(c, new) == [LX.PANEL[key][0]], key
    # the stop-pressure dial does nothing while the switch is off
    off = {**c, "P_cutoff": None}
    assert LX.panel_overrides("lab_p_pc", {**LX.panel_values(off), "lab_p_pc": 900.0}, off) == {}
    # opening the valve uses a real area and an opening time inside the run
    ov = LX.panel_overrides("lab_p_vent", {**vals, "lab_p_vent": True}, c)
    assert ov["CdA_vent"] > 0 and 0 < ov["t_vent_open"] < c["t_end"]


# ------------------------------------------------------------------------------------------------ explanations
def test_efficiency_claim_only_for_same_pressure_rise():
    ex = LX.explain(run(eta_s=0.65), run(eta_s=0.85))
    assert ex["groups"] == ["eta_s"] and ex["fair"]
    ma, mb = LX.metrics(run(eta_s=0.65)), LX.metrics(run(eta_s=0.85))
    assert ma["reached"] and mb["reached"] and mb["W"] < ma["W"]
    why = " ".join(kinds(ex, "why"))
    assert "same pressure rise" in why and "reduced" in why
    assert not kinds(ex, "note")
    # switch off: the runs stop on the timer at different pressures -> no "same pressure rise" claim, a note instead
    ex2 = LX.explain(run(eta_s=0.65, P_cutoff=None), run(eta_s=0.85, P_cutoff=None))
    why2 = " ".join(kinds(ex2, "why"))
    assert "same pressure rise" not in why2
    assert kinds(ex2, "note")
    # positive-displacement pump: same mass both times, so the same-mass statement is the supported one
    assert "same 120.0 g" in why2


def test_lower_efficiency_reports_more_energy():
    ex = LX.explain(run(eta_s=0.85), run(eta_s=0.65))
    why = " ".join(kinds(ex, "why"))
    assert "Lowering" in why and "increased" in why


def test_aftercooler_explanations_match_numbers():
    a, b = run(eps_ac=0.0), run(eps_ac=0.9)
    ma, mb = LX.metrics(a), LX.metrics(b)
    ex = LX.explain(a, b)
    why = " ".join(kinds(ex, "why"))
    assert abs(ma["T2_max"] - mb["T2_max"]) < 0.5 and "cannot protect the compressor" in why
    assert mb["m_stored"] > ma["m_stored"] and "held more air" in why
    assert mb["P_drop"] < ma["P_drop"] and "lost less pressure" in why
    assert mb["W"] > ma["W"] and "took more electrical energy" in why


def test_fill_rate_explanation_chain():
    a, b = run(m_dot_rated=0.5e-3), run(m_dot_rated=2.0e-3)
    ma, mb = LX.metrics(a), LX.metrics(b)
    assert mb["T_cut"] > ma["T_cut"] and mb["P_final"] < ma["P_final"] and mb["m_stored"] < ma["m_stored"]
    why = " ".join(kinds(LX.explain(a, b), "why"))
    assert "Filling faster" in why and "hotter" in why and "stored less air" in why
    # insulated tank: the end state does not depend on the fill rate, and the chain is not claimed
    why0 = " ".join(kinds(LX.explain(run(m_dot_rated=0.5e-3, hA=0.0), run(m_dot_rated=2.0e-3, hA=0.0)), "why"))
    assert "Filling faster" not in why0 and "insulated" in why0


def test_hot_day_energy_depends_on_pressure_not_temperature():
    cold = run(**{k: 288.15 for k in LX.DAY})
    hot = run(**{k: 313.15 for k in LX.DAY})
    ma, mb = LX.metrics(cold), LX.metrics(hot)
    assert mb["T2_max"] > ma["T2_max"] + 20 and mb["m_stored"] < ma["m_stored"]
    assert abs(mb["W"] - ma["W"]) / ma["W"] < 0.01             # the physics behind the "same energy" sentence
    why = " ".join(kinds(LX.explain(cold, hot), "why"))
    assert "leaves hotter" in why and "held less air" in why and "Same pressure, same stored energy" in why


def test_cutoff_and_switch_and_limits():
    ex = LX.explain(run(P_cutoff=600e3), run(P_cutoff=1000e3))
    why = " ".join(kinds(ex, "why"))
    assert "higher final pressure ratio" in why and "more energy" in why and "went up" in why
    ex = LX.explain(run(), run(P_cutoff=None))
    assert ex["groups"] == ["switch"]
    assert "safety device" in " ".join(kinds(ex, "why"))
    assert "rating" in " ".join(kinds(ex, "why"))
    # a different change that pushes the tank over its rating gets the generic warning
    ex = LX.explain(run(P_cutoff=1000e3), run(P_cutoff=1400e3))
    assert any("rating" in t for t in kinds(ex, "warn"))


def test_multiple_changes_are_not_attributed():
    ex = LX.explain(run(), run(eta_s=0.85, eps_ac=0.9))
    assert not ex["fair"] and len(ex["groups"]) == 2
    assert not kinds(ex, "why")
    assert "cannot be pinned" in " ".join(kinds(ex, "note"))


def test_vent_and_volume_and_motor():
    ex = LX.explain(run(), run(CdA_vent=2e-6, t_vent_open=150.0))
    assert ex["groups"] == ["vent"] and "escaped" in " ".join(kinds(ex, "what"))
    assert "exergy" in " ".join(kinds(ex, "why"))
    why = " ".join(kinds(LX.explain(run(), run(V_tank=0.010)), "why"))
    assert "bigger tank" in why
    why = " ".join(kinds(LX.explain(run(), run(eta_motor=0.95)), "why"))
    assert "same work" in why


def test_rows_report_both_runs():
    r = LX.rows(LX.metrics(run()), LX.metrics(run(eps_ac=0.9)))
    assert len(r) == len(LX.ROWS)
    air = next(x for x in r if x["Quantity"] == "Air stored")
    assert air["After"] > air["Before"] and air["Change"] == pytest.approx(air["After"] - air["Before"], abs=0.02)


# ------------------------------------------------------------------------------------------------ guided experiments
EXPECTED = {"compressor": 0, "aftercooler": 2, "fill_rate": 0, "wall": 0, "hot_day": 2, "safety": 1}


@pytest.mark.parametrize("e", LX.EXPERIMENTS, ids=lambda e: e.id)
def test_experiment_is_consistent(e):
    base = LX.exp_base(e)
    assert LX.exp_status(e, base) == "ready"
    after = {**base, **e.target}
    assert LX.exp_status(e, after) == "done"
    # the change is made with the console: the target must be reachable by the control for this group
    key = next(k for k, v in LX.PANEL.items() if v[0] == e.group)
    rng = LX.PANEL[key][3]
    if rng is not None:
        val = LX.panel_values(after)[key]
        lo, hi, step = rng
        assert lo <= val <= hi and abs((val - lo) / step - round((val - lo) / step)) < 1e-6
    ra = simulate_fill(FillConfig(**base))
    rb = simulate_fill(FillConfig(**after))
    ma, mb = LX.metrics(ra), LX.metrics(rb)
    ans = LX.exp_answer(e, ma, mb)
    assert ans == EXPECTED[e.id]                # the computed answer agrees with the physics
    assert 0 <= ans < len(e.options)
    ex = LX.explain(ra, rb)
    assert ex["fair"] and ex["groups"] == [e.group]
    assert kinds(ex, "why") or e.id == "safety"
    if e.id == "safety":
        assert "rating" in " ".join(kinds(ex, "why"))


def test_experiment_status_detects_wrong_moves():
    e = LX.EXP_BY_ID["compressor"]
    base = LX.exp_base(e)
    assert LX.exp_status(e, {**base, "eta_s": 0.5}) == "wrong_dir"
    assert LX.exp_status(e, {**base, "eta_s": 0.85, "hA": 3.0}) == "other"
    assert LX.exp_status(e, {**base, "hA": 3.0}) == "other"
    s = LX.EXP_BY_ID["safety"]
    assert LX.exp_status(s, {**LX.exp_base(s), "P_cutoff": 900e3}) == "other"      # moved the dial, not the switch
