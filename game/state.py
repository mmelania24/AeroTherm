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


PROGRESS_KEYS = ("garage", "active_id", "lessons_done", "lab_exp_done", "tank_for_launch", "built_from_scratch")


def export_json() -> str:
    """Session file: aircraft (My Aircraft), lab settings, saved cases, mission results, settings and progress.
    Flight recordings are not included (they can be tens of MB); achievements they earned are kept (ach_latched)."""
    ss = st.session_state
    d = dict(build=ss.build, fill_overrides=ss.fill_overrides, cases=ss.cases, mission_results=ss.mission_results,
             settings=ss.settings, ach_latched=sorted(ss.get("ach_latched", set())))
    d.update({k: ss[k] for k in PROGRESS_KEYS if k in ss})
    return json.dumps(d, indent=2, default=float)


def import_json(text: str):
    d = json.loads(text)
    ss = st.session_state
    for k in ("build", "fill_overrides", "cases", "mission_results", "settings") + PROGRESS_KEYS:
        if k in d:
            ss[k] = d[k]
    if "ach_latched" in d:
        ss.ach_latched = set(d["ach_latched"])
    if d.get("garage") and d.get("active_id"):
        from . import garage
        if d["active_id"] in [a["id"] for a in ss.garage]:
            garage.activate(ss, d["active_id"])          # keep ss.build in step with the active aircraft
