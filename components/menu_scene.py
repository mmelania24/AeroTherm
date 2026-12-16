"""Main-menu 3D hangar scene (components/menu3d/menu.js + the shared aircraft model)."""
from __future__ import annotations

import math
from pathlib import Path

import streamlit as st

_DIR = Path(__file__).parent
_FILES = [_DIR / "shared" / "aircraft3d.js", _DIR / "menu3d" / "menu.js"]


def _version() -> float:
    return max(f.stat().st_mtime for f in _FILES)


@st.cache_resource(max_entries=1)
def _component(version: float = 0.0):   # version = source timestamp, so an edited JS file reloads without a restart
    js = "\n".join(f.read_text() for f in _FILES)
    return st.components.v2.component("aerotherm_menu3d", js=js, html="<div></div>", isolate_styles=True)


def _safe(v):
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, dict):
        return {k: _safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_safe(x) for x in v]
    return v


def menu_scene(geo: dict, stats: dict, info: dict, key: str = "menu3d"):
    keep = {k: stats.get(k) for k in ("mass", "endurance_min", "V_stall", "complete", "ready", "done", "total")}
    _component(_version())(data=_safe(dict(geo=geo, stats=keep, info=info)), key=key)
