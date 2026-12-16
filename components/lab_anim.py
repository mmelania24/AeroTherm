"""Wrapper for the Category 6 SVG animator (components/lab/lab.js)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import streamlit as st

_JS = Path(__file__).parent / "lab" / "lab.js"


@st.cache_resource(max_entries=1)
def _component(version: float = 0.0):   # version = source timestamp, so an edited JS file reloads without a restart
    return st.components.v2.component("aerotherm_lab_anim", js=_JS.read_text(), html="<div></div>")


def lab_animation(res, cfg, sid: str, key: str = "lab_anim", dbg: str = "", hl: list | None = None, changed: str = ""):
    """hl: rig components to highlight after a change (ids in lab.js HLBOX); changed: what the player changed."""
    d = res.data
    n = len(res.t)
    idx = np.unique(np.linspace(0, n - 1, min(n, 500)).astype(int))
    keys = ["P", "T", "m", "T2", "T3", "m_in", "m_out", "W_comp", "W_elec", "Q_ac", "Q_wall", "U", "Phi", "r"]
    series = {"t": [float(x) for x in res.t[idx]]}
    for k in keys:
        series[k] = [float(x) for x in np.asarray(d[k])[idx]]
    # the compressor exit/line temperatures are meaningless while stopped: hold last running value for colour scale
    hl = list(hl or [])
    data = dict(sid=f"{sid}|{','.join(hl)}|{changed}", series=series, V=cfg.V_tank, T_amb=cfg.T_amb, T_in=cfg.T_in, P_in=cfg.P_in,
                dP_line=cfg.dP_line, eps=cfg.eps_ac, T2_limit=cfg.T2_limit, P_gauge_max=cfg.P_cutoff or 0,
                P_rating=cfg.P_tank_limit, eta_motor=cfg.eta_motor, hl=hl, changed=changed, dbg=dbg)
    _component(_JS.stat().st_mtime)(data=data, key=key)
