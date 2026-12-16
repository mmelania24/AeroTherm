"""
PROGRESSION: achievements, personal bests and improvement tracking — all evaluated from real results
(the authoritative Python replay of each flight, mission scores, the lab tank, saved designs, completed lessons).
Nothing academic is ever locked; achievements unlock only cosmetic livery options.
"""
from __future__ import annotations

import streamlit as st

ss = st.session_state
K0 = 273.15


def _flights():
    return ss.get("flights", [])


def _ok(f):
    return not str(f.get("reason", "")).startswith("Crash")


def _st(f):
    return f["replay"]["state"]


def _cool(f):
    s, p = _st(f), f["p"]
    return (s["t"] >= 60 and s["max_Tb"] - K0 <= p["T_lim_b"] - 10 and s["max_Te"] - K0 <= p["T_lim_e"] - 10
            and s["max_Tm"] - K0 <= p["T_lim_m"] - 10)


def _airborne(f):
    agl = f["replay"]["data"].get("agl")
    return agl is not None and len(agl) > 0 and float(max(agl)) > 2.0


def _wh_per_km(f):
    s = _st(f)
    return (s["E_chem"] / 3600) / (s["dist"] / 1000) if s["dist"] > 500 else None


# (id, title, how to earn it, test, cosmetic unlocked)
ACHIEVEMENTS = [
    ("first_flight", "First Flight", "Fly for at least 10 seconds without crashing.",
     lambda: any(_ok(f) and _st(f)["t"] >= 10 and _airborne(f) for f in _flights()), None),
    ("greaser", "Greaser", "Land with a sink rate below 1 m/s.",
     lambda: any(_st(f).get("n_touch", 0) > 0 and not _st(f)["crashed"] and _airborne(f) and _st(f).get("touch_sink", 9) < 1.0
                 for f in _flights()), ("decal", "ring")),
    ("cool_head", "Cool Head", "Fly at least 60 s with every component 10 °C or more below its limit.",
     lambda: any(_ok(f) and _cool(f) for f in _flights()), ("paint", "Sky blue")),
    ("long_hauler", "Long Hauler", "Stay up for 5 minutes in one flight.", lambda: any(_ok(f) and _st(f)["t"] >= 300 for f in _flights()), None),
    ("cross_country", "Cross-Country", "Cover 2 km in one flight.", lambda: any(_ok(f) and _st(f)["dist"] >= 2000 for f in _flights()), ("paint", "Forest green")),
    ("efficient", "Efficiency Expert", "Fly over 1 km using less than 4 Wh per km.",
     lambda: any(_ok(f) and (_wh_per_km(f) or 99) < 4.0 and _st(f)["dist"] >= 1000 for f in _flights()), ("decal", "wave")),
    ("charged", "Charged Up", "Charge the catapult tank in the Experiment Lab.", lambda: bool(ss.get("tank_for_launch")), None),
    ("catapult", "Launch Officer", "Take off from the pneumatic catapult.",
     lambda: any(int(f["log"].get("launch_step", -1)) >= 0 for f in _flights()), ("paint", "Safety orange")),
    ("mission", "Mission Specialist", "Complete any mission.", lambda: any(m.get("success") for m in ss.get("mission_results", {}).values()),
     ("paint", "Trojan gold")),
    ("campaign", "Campaign Complete", "Complete all seven missions.",
     lambda: sum(1 for m in ss.get("mission_results", {}).values() if m.get("success")) >= 7, ("decal", "star")),
    ("builder", "From the Ground Up", "Finish an aircraft you started from an empty platform.", lambda: bool(ss.get("built_from_scratch")), None),
    ("designer", "Design Studio", "Keep three or more aircraft in My Aircraft.", lambda: len(ss.get("garage", [])) >= 3, ("paint", "Violet")),
    ("scholar", "Scholar", "Complete five interactive lessons.", lambda: len(ss.get("lessons_done", {})) >= 5, None),
    ("professor", "Thermo Professor", "Complete all fourteen interactive lessons.", lambda: len(ss.get("lessons_done", {})) >= 14, ("paint", "USC cardinal")),
    ("lab_tech", "Lab Technician", "Complete three guided experiments in the Experiment Lab.",
     lambda: len(ss.get("lab_exp_done", {})) >= 3, None),
]
FREE_PAINTS = {"Arctic white", "Graphite", "Racing red", "Cyan", "Navy", "Black"}
FREE_DECALS = {"none", "bolt", "cross", "chevron"}


def earned() -> dict:
    """Achievements earned so far.  Once earned they stay earned (latched in the session), so the flight recorder can
    drop old flights to bound memory without taking achievements away."""
    latched = ss.setdefault("ach_latched", set())
    out = {}
    for aid, title, how, test, unlock in ACHIEVEMENTS:
        if aid in latched:
            out[aid] = True
            continue
        try:
            out[aid] = bool(test())
        except Exception:          # a malformed old record never breaks the page
            out[aid] = False
        if out[aid]:
            latched.add(aid)
    return out


def unlocked_paints() -> set:
    e = earned()
    return FREE_PAINTS | {u[1] for aid, _, _, _, u in ACHIEVEMENTS if u and u[0] == "paint" and e.get(aid)}


def unlocked_decals() -> set:
    e = earned()
    return FREE_DECALS | {u[1] for aid, _, _, _, u in ACHIEVEMENTS if u and u[0] == "decal" and e.get(aid)}


def unlock_hint(kind: str, value: str) -> str | None:
    for aid, title, how, _, u in ACHIEVEMENTS:
        if u == (kind, value):
            return f"Unlocked by '{title}': {how}"
    return None


def personal_bests() -> list[tuple[str, str, str]]:
    fl = [f for f in _flights() if _ok(f)]
    rows = []
    if fl:
        f = max(fl, key=lambda f: _st(f)["t"]); rows.append(("Longest flight", f"{_st(f)['t']:.0f} s", f"flight #{f['id']}"))
        f = max(fl, key=lambda f: _st(f)["dist"]); rows.append(("Longest distance", f"{_st(f)['dist'] / 1000:.2f} km", f"flight #{f['id']}"))
        eff = [(f, _wh_per_km(f)) for f in fl if _wh_per_km(f)]
        if eff:
            f, v = min(eff, key=lambda x: x[1]); rows.append(("Lowest energy per km (> 0.5 km)", f"{v:.2f} Wh/km", f"flight #{f['id']}"))
        f = min(fl, key=lambda f: _st(f)["max_Tm"]) if any(_st(f)["t"] > 60 for f in fl) else None
        if f is not None:
            rows.append(("Coolest motor (flights > 60 s)", f"{_st(f)['max_Tm'] - K0:.1f} °C peak", f"flight #{f['id']}"))
    for mid, r in sorted(ss.get("mission_results", {}).items()):
        rows.append((f"Best score {mid}", f"{r.get('score', 0):.0f}/100", "success" if r.get("success") else "not yet completed"))
    return rows


def render() -> None:
    e = earned()
    n = sum(e.values())
    st.markdown(f"**{n} of {len(ACHIEVEMENTS)} achievements earned.** Achievements only unlock paints and decals; every "
                "lesson, mission, tool and Engineering Center page is always open.")
    st.progress(n / len(ACHIEVEMENTS))
    cols = st.columns(3)
    for i, (aid, title, how, _, unlock) in enumerate(ACHIEVEMENTS):
        got = e[aid]
        extra = f" · unlocks {unlock[0]} '{unlock[1]}'" if unlock else ""
        cols[i % 3].markdown(f'<div class="at-co at-co-{"next" if got else "tip"}"><b>{"✔ EARNED" if got else "○ NOT YET"} · {title}</b>'
                             f'<div>{how}{extra}</div></div>', unsafe_allow_html=True)
    st.markdown("#### Personal bests")
    pb = personal_bests()
    if pb:
        st.dataframe([dict(Record=a, Value=b, From=c) for a, b, c in pb], hide_index=True, width="stretch")
    else:
        st.caption("Fly a flight to set your first personal bests.")
    st.markdown("#### Improvement over attempts")
    rows = [dict(attempt=i + 1, mission=f["mission"], score=f["ev"]["score"]) for i, f in enumerate(_flights()) if f.get("ev")]
    if len(rows) >= 2:
        import plotly.express as px
        fig = px.line(rows, x="attempt", y="score", color="mission", markers=True, template="plotly_dark",
                      labels={"attempt": "Flight number (this session)", "score": "Engineering score / 100"})
        fig.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10), paper_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch")
    else:
        st.caption("Fly a mission at least twice to see your score trend.")
