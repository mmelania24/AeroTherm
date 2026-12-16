"""Python wrapper for the browser flight simulator (Streamlit components v2 — no build step)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import streamlit as st

_DIR = Path(__file__).parent / "flight"


@st.cache_resource
def _component():
    js = (_DIR / "physics.js").read_text() + "\n" + (_DIR / "main.js").read_text()
    return st.components.v2.component("aerotherm_flight_sim", js=js, html="<div></div>", isolate_styles=True)


def _clean(o):
    """JSON-safe copy (drops non-numeric helper entries such as part names)."""
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items() if k not in ("names",)}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    return o


def flight_sim(*, sid: str, params: dict, env: dict, start: dict, mission: dict | None = None,
               launch: dict | None = None, settings: dict | None = None, replay: dict | None = None, key: str = "flight"):
    data = _clean(dict(sid=sid, p=params, env=env, start=start, mission=mission or {}, launch=launch or {},
                       settings=settings or {}, replay=replay))
    res = _component()(data=data, key=key, on_flight_log_change=lambda: None)
    return getattr(res, "flight_log", None) if res is not None else None
