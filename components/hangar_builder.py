"""Wrapper for the drag-and-drop hangar (components/hangar/hangar.js)."""
from __future__ import annotations

import math
from pathlib import Path

import streamlit as st

from game.catalog import CATALOG, SLOTS, BATTERY_POSITIONS

_JS = Path(__file__).parent / "hangar" / "hangar.js"


@st.cache_resource(max_entries=1)
def _component(version: float = 0.0):   # version = source timestamp, so an edited JS file reloads without a restart
    return st.components.v2.component("aerotherm_hangar", js=_JS.read_text(), html="<div></div>", isolate_styles=True)


def _json_safe(v):
    if isinstance(v, (int, float, str, bool)) or v is None:
        return v if not (isinstance(v, float) and not math.isfinite(v)) else None
    if isinstance(v, dict):
        return {k: _json_safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_json_safe(x) for x in v]
    return str(v)


def hangar(build: dict, summary: dict, key: str = "hangar"):
    data = dict(catalog=_json_safe(CATALOG), slots={k: list(v) for k, v in SLOTS.items()}, bat_pos=BATTERY_POSITIONS,
                build=build, summary=_json_safe(summary))
    res = _component(_JS.stat().st_mtime)(data=data, key=key, on_build_change=lambda: None)
    return getattr(res, "build", None) if res is not None else None
