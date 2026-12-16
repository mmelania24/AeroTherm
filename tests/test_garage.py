"""Garage / hangar game layer: presets are flyable, stats are real engine numbers, deltas are real recalculations."""
from __future__ import annotations

import copy

import pytest

from engine.aircraft import build_params, performance_summary
from game import garage
from game.catalog import CATALOG, DEFAULT_BUILD, REQUIRED


@pytest.mark.parametrize("key", list(garage.PRESETS))
def test_presets_pass_preflight(key):
    ok, msg = garage.preset_check(key)
    assert ok, msg


def test_stats_match_engine_for_complete_build():
    s = garage.stats(DEFAULT_BUILD)
    p = build_params(DEFAULT_BUILD)
    ps = performance_summary(p)
    assert s["complete"] and s["ready"]
    assert s["mass"] == pytest.approx(p["mass"], rel=1e-12)
    assert s["V_stall"] == pytest.approx(ps["V_stall"], rel=1e-12)
    assert s["energy_Wh"] == pytest.approx(ps["energy_Wh"], rel=1e-12)


def test_partial_mass_equals_engine_mass_when_complete():
    """The incomplete-build mass/CG uses the same stations as the engine, so they agree once every part is in."""
    m, x = garage.partial_mass(DEFAULT_BUILD)
    p = build_params(DEFAULT_BUILD)
    assert m == pytest.approx(p["mass"], rel=1e-9)
    assert x == pytest.approx(p["x_cg"], rel=1e-9)


def test_incomplete_build_reports_progress_without_engine_numbers():
    b = copy.deepcopy(garage.EMPTY_BUILD)
    s = garage.stats(b)
    assert not s["complete"] and s["done"] == 0 and s["total"] == len(REQUIRED) and s["mass"] == 0
    b["fuselage"] = "fus_trainer"
    b["battery"] = next(iter(CATALOG["battery"]))
    s = garage.stats(b)
    assert s["done"] == 2 and s["mass"] > 0 and s["energy_Wh"] > 0
    assert "V_stall" not in s and "endurance_min" not in s          # nothing invented for an aircraft that cannot fly


def test_swap_deltas_are_differences_of_recalculated_stats():
    alt = [pid for pid in CATALOG["motor"] if pid != DEFAULT_BUILD["motor"]][0]
    d = garage.swap_deltas(DEFAULT_BUILD, "motor", alt)
    before = garage.stats(DEFAULT_BUILD)
    after = garage.stats(dict(DEFAULT_BUILD, motor=alt))
    assert d["rows"], "a motor swap must change something"
    for r in d["rows"]:
        assert r["after"] == pytest.approx(after[r["key"]])
        assert r["delta"] == pytest.approx(after[r["key"]] - before[r["key"]])
    mass = next(r for r in d["rows"] if r["key"] == "mass")
    assert mass["delta"] == pytest.approx(CATALOG["motor"][alt]["mass"] - CATALOG["motor"][DEFAULT_BUILD["motor"]]["mass"])
    if abs(mass["delta"]) > 1e-3:
        assert mass["good"] == (mass["delta"] < 0)                  # lighter is better


def test_swap_into_empty_slot_has_no_fake_delta():
    b = dict(DEFAULT_BUILD, motor=None)
    d = garage.swap_deltas(b, "motor", DEFAULT_BUILD["motor"])
    assert d["ready_after"]
    for r in d["rows"]:
        if r["key"] not in ("mass", "energy_Wh"):
            assert r["delta"] is None                                # incomplete → complete: no 'before' value to compare


def test_fuselage_swap_clamps_payload():
    b = dict(DEFAULT_BUILD, fuselage="fus_cargo", payload_kg=CATALOG["fuselage"]["fus_cargo"]["payload_max"])
    small = min(CATALOG["fuselage"], key=lambda k: CATALOG["fuselage"][k]["payload_max"])
    notes = garage.compatibility(b, "fuselage", small)
    if CATALOG["fuselage"][small]["payload_max"] < b["payload_kg"]:
        assert any("Payload" in n for n in notes)


def test_skid_gear_compatibility_note():
    assert any("catapult" in n for n in garage.compatibility(DEFAULT_BUILD, "gear", "gear_skid"))


def test_geometry_lists_every_slot_and_livery():
    g = garage.geometry(DEFAULT_BUILD, {"primary": "#990000"})
    assert all(s in g for s in garage.PART_SLOTS)
    assert g["livery"]["primary"] == "#990000" and g["livery"]["secondary"] == garage.DEFAULT_LIVERY["secondary"]
    assert garage.geometry(garage.EMPTY_BUILD)["wing"] is None


class _SS(dict):
    """Minimal stand-in for st.session_state (attribute + item access)."""
    __getattr__ = dict.__getitem__
    __setattr__ = dict.__setitem__


def test_garage_lifecycle_keeps_active_build_in_sync():
    ss = _SS()
    garage.init(ss)
    first = garage.active(ss)
    assert ss.build == first["build"]
    a = garage.add(ss, garage.unique_name(ss, "Test"), garage.PRESETS["racer"]["build"])
    assert ss.active_id == a["id"] and ss.build == a["build"]
    c = garage.duplicate(ss, a["id"])
    assert c["name"] != a["name"] and c["build"] == a["build"]
    ss.build = dict(ss.build, payload_kg=0.25)
    garage.init(ss)                                                    # each rerun syncs edits into the active aircraft
    assert garage.active(ss)["build"]["payload_kg"] == 0.25
    garage.remove(ss, garage.active(ss)["id"])
    assert len(ss.garage) == 2 and ss.build == garage.active(ss)["build"]
