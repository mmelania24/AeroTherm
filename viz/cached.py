"""Shared cached runners, so pages that show the same heavy result (validation suite, parameter studies, standard lab
run) compute it once per server instead of once per page.  Entries are bounded to keep memory flat."""
from __future__ import annotations

import json
import time
from dataclasses import asdict

import streamlit as st

from engine.tank_system import FillConfig, simulate_fill


@st.cache_data(show_spinner="Running the validation suite…", max_entries=1)
def validation():
    from engine.validation import run_all
    t0 = time.perf_counter()
    rows = run_all()
    return rows, time.perf_counter() - t0


@st.cache_data(show_spinner="Running the parameter study on the engine…", max_entries=8)
def investigation(k: int):
    from investigations.studies import RUNNERS
    return RUNNERS[k]()


@st.cache_data(show_spinner=False, max_entries=16)
def fill(cfg_json: str):
    return simulate_fill(FillConfig(**json.loads(cfg_json)))


def fill_cfg(**over) -> str:
    return json.dumps({**asdict(FillConfig()), **over}, sort_keys=True)
