"""Session file round trip: aircraft (My Aircraft), progress and latched achievements survive save -> load."""
import copy
import json

import streamlit as st

from game import garage, state
from game.catalog import DEFAULT_BUILD


class FakeSession(dict):
    def __getattr__(self, k):
        try:
            return self[k]
        except KeyError as e:
            raise AttributeError(k) from e

    def __setattr__(self, k, v):
        self[k] = v


def _session():
    ss = FakeSession(build=copy.deepcopy(DEFAULT_BUILD), fill_overrides={"eps_ac": 0.9}, cases=[], mission_results={"M2": {"score": 76.0, "success": True}},
                     settings={"invert": False})
    garage.init(ss)
    garage.add(ss, "Second", {**DEFAULT_BUILD, "motor": "mot_pro"}, make_active=True)
    ss.lessons_done = {"compress": 1.0}
    ss.lab_exp_done = {"aftercooler": 2.0}
    ss.ach_latched = {"charged", "mission"}
    ss.tank_for_launch = dict(P=642e3, T=298.15, V=0.005, source="test")
    return ss


def test_session_file_round_trip(monkeypatch):
    src = _session()
    monkeypatch.setattr(st, "session_state", src)
    text = state.export_json()
    d = json.loads(text)
    assert {"garage", "active_id", "lessons_done", "lab_exp_done", "ach_latched", "tank_for_launch"} <= set(d)
    dst = FakeSession(build=copy.deepcopy(DEFAULT_BUILD), fill_overrides={}, cases=[], mission_results={}, settings={})
    garage.init(dst)
    monkeypatch.setattr(st, "session_state", dst)
    state.import_json(text)
    assert [a["name"] for a in dst.garage] == [a["name"] for a in src.garage]
    assert dst.active_id == src.active_id and dst.build == src.build and dst.build["motor"] == "mot_pro"
    assert dst.lessons_done == src.lessons_done and dst.lab_exp_done == src.lab_exp_done
    assert dst.ach_latched == {"charged", "mission"} and isinstance(dst.ach_latched, set)
    assert dst.fill_overrides == {"eps_ac": 0.9} and dst.mission_results["M2"]["success"]
