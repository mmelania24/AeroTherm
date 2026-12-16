"""Wrapper for the Build Your Aircraft component (components/builder/builder.js + shared aircraft model).

Python precomputes everything the browser shows: part cards, the 3D geometry of every catalog part, and for every
part the engine-recalculated statistics if it were installed (garage.swap_deltas)."""
from __future__ import annotations

import math
from pathlib import Path

import streamlit as st

from game import garage, progress
from game.catalog import CATALOG, REQUIRED, SLOTS

_DIR = Path(__file__).parent
_FILES = [_DIR / "shared" / "aircraft3d.js", _DIR / "builder" / "builder.js"]


def _version() -> float:
    return max(f.stat().st_mtime for f in _FILES)


@st.cache_resource(max_entries=1)
def _component(version: float = 0.0):   # version = source timestamp, so an edited JS file reloads without a restart
    js = "\n".join(f.read_text() for f in _FILES)
    return st.components.v2.component("aerotherm_builder", js=js, html="<div></div>", isolate_styles=True)


def _safe(v):
    if isinstance(v, float):
        return v if math.isfinite(v) else None
    if isinstance(v, dict):
        return {k: _safe(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_safe(x) for x in v]
    return v


def _spec(slot, pt):
    if slot == "fuselage":
        return f"{pt['mass']:.2f} kg · payload bay {pt['payload_max']:.1f} kg"
    if slot == "wing":
        return f"{pt['span']:.1f} m span · area {pt['span'] * pt['chord']:.2f} m² · {pt['mass']:.2f} kg"
    if slot == "gear":
        kind = "belly skid, catapult launch only" if pt["skid"] else ("retractable" if pt["retract"] else "fixed tricycle")
        return f"{kind} · {pt['mass']:.2f} kg"
    if slot == "motor":
        return f"{pt['P_max']:.0f} W · efficiency {pt['eta'] * 100:.0f} % · {pt['mass']:.2f} kg"
    if slot == "battery":
        return f"{pt['Ns']}S {pt['C'] * 1000:.0f} mAh · {pt['mass']:.2f} kg"
    if slot == "propeller":
        return f"{pt['D'] * 39.37:.0f} in diameter · {pt['mass'] * 1000:.0f} g"
    if slot == "esc":
        return f"{pt['I_max']:.0f} A rating · efficiency {pt['eta'] * 100:.0f} %"
    if slot == "cooling":
        return {"cool_none": "no inlet · no drag", "cool_scoop": "ram-air scoop · small drag",
                "cool_duct": "duct + ESC heat sink · most drag"}[next(k for k, v in CATALOG["cooling"].items() if v is pt)]
    return f"{pt['mass']:.2f} kg"


def _icon_k(slot, pt):
    return {"fuselage": 1.0 if pt.get("payload_max", 0) > 1.5 else 0.0, "wing": pt.get("span", 1.6) / 2.0,
            "motor": pt.get("P_max", 350) / 500, "propeller": pt.get("D", 0.33) / 0.381, "battery": pt.get("mass", 0.36) / 0.45,
            "esc": pt.get("I_max", 60) / 80, "cooling": pt.get("cool_frac", 0.1) if pt.get("CD0", 0) > 0 else 0.0,
            "gear": 2.0 if pt.get("skid") else 1.0}.get(slot, 1.0)


@st.cache_data(max_entries=64, show_spinner=False)
def _payload(build_key: str, build: dict, livery: dict, aid: str, locked_p: tuple, locked_d: tuple):
    cards, geo_parts, deltas, compat = {}, {}, {}, {}
    for s in garage.PART_SLOTS:
        cards[s], geo_parts[s], deltas[s], compat[s] = {}, {}, {}, {}
        for pid, pt in CATALOG[s].items():
            cards[s][pid] = dict(name=pt["name"], spec=_spec(s, pt), purpose=pt.get("purpose", ""), thermo=pt.get("thermo", ""),
                                 pros=pt.get("pros", ""), cons=pt.get("cons", ""), icon_k=_icon_k(s, pt),
                                 payload_max=pt.get("payload_max"))
            geo_parts[s][pid] = garage.geometry({s: pid})[s]
            if build.get(s) != pid:
                deltas[s][pid] = dict(rows=garage.swap_deltas(build, s, pid)["rows"])
            compat[s][pid] = garage.compatibility(build, s, pid)
    stt = garage.stats(build)
    stt["missing"] = [SLOTS[s][0] for s in REQUIRED if not build.get(s)]
    fus = CATALOG["fuselage"].get(build.get("fuselage") or "")
    hints = {}
    for nm in locked_p:
        hints[nm] = progress.unlock_hint("paint", nm) or ""
    for d in locked_d:
        hints["decal:" + d] = progress.unlock_hint("decal", d) or ""
    return _safe(dict(
        aid=aid, geo=garage.geometry(build, livery), geoParts=geo_parts, cards=cards, deltas=deltas, compat=compat,
        stats=stt, missing=stt["missing"], required=list(REQUIRED), delta_keys=[list(k) for k in garage.DELTA_KEYS],
        paints=garage.PAINTS, stripes=garage.STRIPES, decals=garage.DECALS, locked_paints=list(locked_p),
        locked_decals=list(locked_d), unlock_hints=hints, payload_max=fus["payload_max"] if fus else 0.0,
        fus_name=fus["name"] if fus else ""))


def builder(build: dict, livery: dict, aid: str, key: str = "builder"):
    import json
    lp = tuple(sorted(set(garage.PAINTS) - progress.unlocked_paints()))
    ld = tuple(sorted(set(garage.DECALS) - progress.unlocked_decals()))
    data = _payload(json.dumps([build, livery], sort_keys=True, default=str), build, livery, aid, lp, ld)
    res = _component(_version())(data=data, key=key, on_event_change=lambda: None)
    return getattr(res, "event", None) if res is not None else None
