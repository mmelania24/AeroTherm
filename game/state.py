"""Session-state management: one shared aircraft configuration, Category 6 rig settings, saved cases, flights."""
from __future__ import annotations

import copy
import json

import streamlit as st

from .catalog import DEFAULT_BUILD


def init():
    ss = st.session_state
    ss.setdefault("build", copy.deepcopy(DEFAULT_BUILD))
    ss.setdefault("fill_overrides", {})          # FillConfig fields set in the lab
    ss.setdefault("tank_for_launch", None)       # (P, T, V) of the last charged tank, used by the catapult
    ss.setdefault("cases", [])                   # saved simulation cases for comparison
    ss.setdefault("flights", [])                 # completed flight debriefs
    ss.setdefault("mission_results", {})         # mission id -> best result
    ss.setdefault("settings", dict(invert=False, assist=True, thermal_scale="fixed", t_min=0, t_max=120,
                                   units="SI-course", show_math=True, quality="auto", show_fps=False))
    ss.setdefault("flight_nonce", 0)


def export_json() -> str:
    ss = st.session_state
    return json.dumps(dict(build=ss.build, fill_overrides=ss.fill_overrides, cases=ss.cases,
                           mission_results=ss.mission_results, settings=ss.settings), indent=2, default=float)


def import_json(text: str):
    d = json.loads(text)
    ss = st.session_state
    for k in ("build", "fill_overrides", "cases", "mission_results", "settings"):
        if k in d:
            ss[k] = d[k]
