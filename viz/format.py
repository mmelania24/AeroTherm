"""Display helpers: unit conversion for the interface only (engine stays in SI)."""
from __future__ import annotations

import math

K0 = 273.15


def kpa(p):  return p / 1000.0
def kj(e):   return e / 1000.0
def kw(w):   return w / 1000.0
def degc(t): return t - K0


def num(v, d=2):
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "—"
    return f"{v:,.{d}f}"


def kpi(label, value, unit="", d=1, state=""):
    return (f'<div class="at-kpi {state}"><div class="l">{label}</div>'
            f'<div class="v">{num(value, d)}<span class="u">{unit}</span></div></div>')


def kpi_row(items):
    import streamlit as st
    cols = st.columns(len(items))
    for c, it in zip(cols, items):
        c.markdown(kpi(*it), unsafe_allow_html=True)


def card(title, body_html):
    return f'<div class="at-card"><h4>{title}</h4>{body_html}</div>'


def badges(*kinds):
    names = {"sssf": ("SSSF device", "b-sssf"), "trans": ("Transient CV", "b-trans"),
             "ext": ("Beyond AME 310", "b-ext"), "course": ("AME 310 method", "b-course")}
    return "".join(f'<span class="at-badge {names[k][1]}">{names[k][0]}</span>' for k in kinds)
