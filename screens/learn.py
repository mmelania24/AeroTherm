"""INTERACTIVE LESSONS: fourteen Predict -> Experiment -> Observe -> Understand -> Challenge lessons.

Every number comes from the engine (game/lessons.py); predictions and challenges are graded against engine results.
The original Learn content (method, course worked examples, glossary) is on the Course Reference page.
"""
from __future__ import annotations

import re
import time

import streamlit as st

from engine.aircraft import build_params
from game import garage
from game.catalog import DEFAULT_BUILD
from game.lessons import BY_ID, LESSONS, defaults
from viz import ui
from viz.format import badges, num
from viz.plots import config as pcfg

ss = st.session_state
ss.setdefault("lessons_done", {})
ss.setdefault("lesson_state", {})
STAGES = ["Predict", "Experiment", "Observe", "Understand", "Challenge"]

# aircraft-based lessons use the active aircraft when it is finished
if garage.is_complete(ss.build):
    try:
        P_AC, AC_NAME = build_params(ss.build), garage.active(ss)["name"]
    except ValueError:
        P_AC, AC_NAME = build_params(DEFAULT_BUILD), "ADT Challenger (your design has an invalid payload)"
else:
    P_AC, AC_NAME = build_params(DEFAULT_BUILD), "ADT Challenger (your aircraft is not finished yet)"


def b(text: str) -> str:
    """**bold** -> <b>bold</b> for text placed inside HTML callouts (Markdown is not parsed there)."""
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)


def _temp_color(T):
    """0 degC blue -> 125 degC amber -> 250 degC red (same idea as Thermal Vision)."""
    f = min(1.0, max(0.0, (T - 273.15) / 250.0))
    a, b2, w = ((96, 165, 250), (245, 179, 53), f / 0.5) if f <= 0.5 else ((245, 179, 53), (239, 68, 68), (f - 0.5) / 0.5)
    return "rgb({},{},{})".format(*(int(x + (y - x) * w) for x, y in zip(a, b2)))


def flow_strip(stations):
    """Horizontal picture of the flow path: coloured boxes by temperature, device boxes in between."""
    parts = []
    for i, (lab, T, sub) in enumerate(stations):
        if T is None:
            parts.append(f'<div class="at-fs-dev"><b>{lab}</b><span>{sub}</span></div>')
        else:
            parts.append(f'<div class="at-fs-st" style="background:{_temp_color(T)}"><b>{lab}</b>'
                         f'<span class="t">{T - 273.15:.0f} °C</span><span>{sub}</span></div>')
        if i < len(stations) - 1:
            parts.append('<div class="at-fs-ar">➜</div>')
    st.markdown(f'<div class="at-fs">{"".join(parts)}</div>', unsafe_allow_html=True)


def kpis(items, prev):
    cols = st.columns(len(items))
    for c, (lab, val, unit, d) in zip(cols, items):
        delta = ""
        if prev and isinstance(val, (int, float)) and isinstance(prev.get(lab), (int, float)):
            dv = val - prev[lab]
            if abs(dv) >= 10 ** (-d) / 2:
                delta = f'<div class="d">{"▲" if dv > 0 else "▼"} {num(abs(dv), d)} {unit}</div>'
        vtxt = val if isinstance(val, str) else num(val, d)
        c.markdown(f'<div class="at-kpi"><div class="l">{lab}</div><div class="v">{vtxt}<span class="u">{unit}</span></div>{delta}</div>',
                   unsafe_allow_html=True)


def stepper(stage):
    cells = []
    for i, nm in enumerate(STAGES):
        cls = "done" if i < stage else ("cur" if i == stage else "")
        cells.append(f'<div class="at-step {cls}"><span>{i + 1}</span>{nm}</div>')
    st.markdown(f'<div class="at-steps">{"".join(cells)}</div>', unsafe_allow_html=True)


def reset_lesson(lid):
    L = BY_ID[lid]
    ss.lesson_state[lid] = {"stage": 0, "pred": None}
    for c in L.controls:
        ss.pop(f"lc_{lid}_{c.key}", None)
    for k in (f"lp_{lid}", f"lchoice_{lid}"):
        ss.pop(k, None)


def open_lesson(lid):
    ss.lesson_cur = lid


# ------------------------------------------------------------------------------------------------ lesson map
cur = ss.get("lesson_cur")
if cur not in BY_ID:
    cur = None

n_done = len(ss.lessons_done)
if cur is None:
    ui.page_header("Interactive Lessons", "Pick a lesson. In each one you predict, experiment with the real model, then "
                   "take a short challenge.", icon="")
    st.progress(n_done / len(LESSONS), text=f"{n_done} of {len(LESSONS)} lessons completed")
    ui.callout("what", "How a lesson works",
               "<b>1 Predict</b> what will happen · <b>2 Experiment</b> with switches and dials · <b>3 Observe</b> the result "
               "· <b>4 Understand</b> why (with the math if you want it) · <b>5 Challenge</b> yourself. About 3 minutes each.")
    for row in range(0, len(LESSONS), 3):
        cols = st.columns(3)
        for c, L in zip(cols, LESSONS[row:row + 3]):
            i = LESSONS.index(L)
            done = L.id in ss.lessons_done
            with c:
                with st.container(border=True, key=f"lescard_{L.id}"):
                    st.markdown(f'<div class="at-les"><div class="n">LESSON {i + 1}{" · ✓ COMPLETED" if done else ""}</div>'
                                f'<div class="t">{L.title}</div><div class="h">{L.hook}</div></div>', unsafe_allow_html=True)
                    st.button("Review" if done else "Start", key=f"les_go_{L.id}", on_click=open_lesson, args=(L.id,),
                              type="secondary" if done else "primary", width="stretch")
    st.page_link(ss["_pages"]["learn_ref"], label="Course reference: the six-step method, worked course examples, glossary",
                 icon=":material/menu_book:")
    st.stop()

# ------------------------------------------------------------------------------------------------ one lesson
L = BY_ID[cur]
idx = LESSONS.index(L)
S = ss.lesson_state.setdefault(cur, {"stage": 0, "pred": None})

top = st.columns([1.2, 3, 1.4])
top[0].button("← All lessons", on_click=open_lesson, args=(None,), width="stretch")
top[1].progress(n_done / len(LESSONS), text=f"Lesson {idx + 1} of {len(LESSONS)} · {n_done} completed")
if idx + 1 < len(LESSONS):
    top[2].button("Next lesson →", key="nx_top", on_click=open_lesson, args=(LESSONS[idx + 1].id,), width="stretch")

ui.page_header(f"Lesson {idx + 1} · {L.title}", L.hook, icon="")
st.markdown(badges(L.badge) + (f"&nbsp; Aircraft used: **{AC_NAME}**" if L.id in ("catapult", "i2r", "chain", "prop", "speed", "hotday") else ""),
            unsafe_allow_html=True)
stepper(S["stage"])

# 1 PREDICT -------------------------------------------------------------------------------------
st.markdown("#### 1 · Predict")
if S["pred"] is None:
    choice = st.radio(L.predict_q, L.predict_opts, index=None, key=f"lp_{cur}")
    c1, c2, _ = st.columns([1.3, 1.3, 3])
    if c1.button("Lock in my prediction", type="primary", disabled=choice is None, width="stretch"):
        S["pred"], S["stage"] = L.predict_opts.index(choice), max(S["stage"], 1)
        st.rerun()
    if c2.button("Skip to the experiment", width="stretch"):
        S["pred"], S["stage"] = -1, max(S["stage"], 1)
        st.rerun()
    st.stop()
st.markdown(f"{L.predict_q}  \nYour prediction: **{L.predict_opts[S['pred']] if S['pred'] >= 0 else '(skipped)'}**")

# 2 EXPERIMENT ----------------------------------------------------------------------------------
st.markdown("#### 2 · Experiment")
st.caption("Change a variable: every number below is recalculated by the AeroTherm engine.")
v = {}
ccols = st.columns(len(L.controls)) if len(L.controls) > 1 else [st.container()]
for col, c in zip(ccols, L.controls):
    key = f"lc_{cur}_{c.key}"
    if key not in ss:
        ss[key] = c.default
    with col:
        if c.kind == "slider":
            v[c.key] = st.slider(c.label, min_value=float(c.lo), max_value=float(c.hi), step=float(c.step), key=key,
                                 format=c.fmt or "%.2f", help=c.help)
        elif c.kind == "toggle":
            v[c.key] = st.toggle(c.label, key=key, help=c.help)
        else:
            v[c.key] = st.radio(c.label, c.options, key=key, horizontal=True, format_func=lambda n: f"{n}S" if isinstance(n, int) else str(n))
r = L.run(v, P_AC)
if r.get("strip"):
    flow_strip(r["strip"])
items = L.kpis(r, v)
kpis(items, S.get("kp_prev") if S.get("kp_v") != v else None)
S["kp_prev"] = {lab: val for lab, val, _, _ in items}
S["kp_v"] = dict(v)
if L.chart:
    st.plotly_chart(L.chart(v, r, P_AC), config=pcfg(), width="stretch", key=f"lch_{cur}")
if S["stage"] == 1:
    if st.button("I've tried it: what did we observe? →", type="primary"):
        S["stage"] = 2
        st.rerun()
    st.stop()

# 3 OBSERVE -------------------------------------------------------------------------------------
st.markdown("#### 3 · Observe")
st.markdown(L.observe(r, v))
ans = L.predict_answer(P_AC)
if S["pred"] >= 0:
    if S["pred"] == ans:
        ui.callout("next", "Your prediction was right", f"{L.predict_opts[ans]}. {L.predict_fact(P_AC)}")
    else:
        ui.callout("warn", "Not quite", f"The model says: <b>{L.predict_opts[ans]}</b>. {L.predict_fact(P_AC)}")
else:
    ui.callout("what", "The answer to the prediction question", f"<b>{L.predict_opts[ans]}</b>. {L.predict_fact(P_AC)}")
if S["stage"] == 2:
    if st.button("Why does this happen? →", type="primary"):
        S["stage"] = 3
        st.rerun()
    st.stop()

# 4 UNDERSTAND ----------------------------------------------------------------------------------
st.markdown("#### 4 · Understand")
ui.callout("why", "Why", b(L.why))
with st.expander("Show Me the Math (numbers from this experiment)", expanded=ui.math_on()):
    for eq in L.math(r, v):
        st.latex(eq)
    st.caption("Notation: Borgnakke & Sonntag; Q > 0 into the system, W > 0 out of it. Air: R = 0.287, c_p = 1.004, "
               "c_v = 0.717 kJ/kg·K, k = 1.40.")
if S["stage"] == 3:
    if st.button("Take the challenge →", type="primary"):
        S["stage"] = 4
        st.rerun()
    st.stop()

# 5 CHALLENGE -----------------------------------------------------------------------------------
st.markdown("#### 5 · Challenge")
ui.callout("what", "Your challenge", b(L.challenge(P_AC)) + ("<br>Use the controls in <b>2 · Experiment</b> above, then check."
                                                          if L.check else ""))
if L.choice:
    opts, ans_fn, fact_fn = L.choice
    pick = st.radio("Your answer", opts, index=None, key=f"lchoice_{cur}")
    if st.button("Check my answer", type="primary", disabled=pick is None):
        ok = opts.index(pick) == ans_fn(P_AC)
        S["result"] = (ok, ("Correct. " if ok else f"Not quite: the model says {opts[ans_fn(P_AC)]}. ") +
                       "Losses at full throttle: " + fact_fn(P_AC) + ".")
else:
    if st.button("Check my answer", type="primary"):
        S["result"] = L.check(v, P_AC)
if S.get("result"):
    ok, msg = S["result"]
    if ok:
        if cur not in ss.lessons_done:
            ss.lessons_done[cur] = time.time()
        st.success("Challenge complete! " + msg)
    else:
        st.warning(msg)

# actions -----------------------------------------------------------------------------------------
st.divider()
a1, a2, a3 = st.columns([1, 1, 2])
a1.button("↺ Try again", on_click=reset_lesson, args=(cur,), width="stretch", help="Start this lesson again from the prediction.")
if idx + 1 < len(LESSONS):
    a2.button("Next lesson →", key="nx_bot", on_click=open_lesson, args=(LESSONS[idx + 1].id,), type="primary", width="stretch")
else:
    a2.button("Back to all lessons", key="nx_bot", on_click=open_lesson, args=(None,), type="primary", width="stretch")
if L.link:
    a3.page_link(ss["_pages"][L.link[0]], label=L.link[1], icon=":material/arrow_forward:")
