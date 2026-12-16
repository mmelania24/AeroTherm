"""FLIGHT DEBRIEF: a simple summary first (what happened, what went well, what limited you, where the energy went),
"change one decision and re-run" (the Python engine re-flies the same inputs), then the replay with Thermal Vision,
temperatures and the energy ledger; flight data, events, the JS-vs-Python check and export in Engineering mode."""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from game import garage, whatif
from game.catalog import CATALOG
from viz import ui

from components.flight_sim import flight_sim
from engine.replay import KEYS
from viz.format import badges, kpi_row, K0
from viz.math_panels import lumped_math
from viz.plots import line, config as pcfg, sankey_tint

ss = st.session_state
ui.page_header("Flight Debrief", "See how your flight went, where the energy went, and what one change would do.", icon="")
if ui.eng():                     # engineering context line; Beginner mode keeps the header short
    st.markdown(badges("trans", "sssf", "course") + "&nbsp; Every flight is logged in the browser and **replayed step by step "
                "in Python** (engine/flight.py); everything below comes from that authoritative replay.", unsafe_allow_html=True)


def flight_sankey(st_):
    Qb, Qe, Qm, W_sh, E_T, E_pl = (max(st_[k], 1e-9) for k in ("Q_b", "Q_e", "Q_m", "W_shaft", "E_thrust", "E_prop_loss"))
    lab = ["Battery energy used", "Heat: battery (I²R)", "Heat: ESC", "Heat: motor", "Shaft work", "Thrust work (moves the aircraft)",
           "Slipstream KE + blade drag"]
    fig = go.Figure(go.Sankey(node=dict(label=lab, color=["#ffb020", "#ff6a4a", "#ff6a4a", "#ff6a4a", "#38c6f4", "#5dff9b", "#c9a0ff"], pad=18),
                              link=dict(source=[0, 0, 0, 0, 4, 4], target=[1, 2, 3, 4, 5, 6],
                                        value=[Qb / 3600, Qe / 3600, Qm / 3600, W_sh / 3600, E_T / 3600, E_pl / 3600])))
    sankey_tint(fig).update_layout(title="Where the battery's energy went (Wh)", height=330)
    return fig


SUGGEST = {"ESC": ("ESC", "a bigger ESC (or the cooling duct)"), "Battery": ("Battery", "a higher-voltage battery"),
           "Motor": ("Motor", "a bigger motor (or the cooling duct)")}


def render_summary(rec, S):
    ev = rec.get("ev")
    if ev:
        verdict, cls = ("MISSION COMPLETE" if ev["success"] else "MISSION NOT COMPLETED") + f" · score {ev['score']:.0f}/100", \
            ("ok" if ev["success"] else "warn")
    elif S["crashed"]:
        verdict, cls = "CRASHED", "bad"
    elif S["landed"]:
        verdict, cls = "LANDED SAFELY", "ok"
    else:
        verdict, cls = "FLIGHT ENDED", "info"
    st.markdown(f'<div class="at-verdict {cls}"><div class="v">{verdict}</div><div class="s">{rec.get("title") or "Free Flight"} · '
                f'{rec.get("aircraft", "your aircraft")} · {rec["reason"]}</div></div>', unsafe_allow_html=True)
    kpi_row([("Flight time", S["t"], "s", 0), ("Distance", S["dist"], "m", 0), ("Battery energy used", S["E_Wh"], "Wh", 2),
             ("Highest altitude", S["max_agl"], "m", 0)])
    kpi_row([("Battery left", 100 * S["soc_end"], "%", 0), ("Average battery power", S["P_avg"], "W", 0),
             (f"Closest to its limit: {S['worst']}", S["peaks"][S["worst"]][0], "°C", 0), ("Its margin to the limit", S["margin"], "K", 0)])
    if ev:
        st.markdown(ev["analysis"])
    good, bad = [], []
    if S["first_over"]:
        bad += [f"The {nm} went over its limit at {t:.0f} s." for nm, t in S["first_over"].items()]
    else:
        good.append(f"Every part stayed below its temperature limit (closest: the {S['worst']}, {S['margin']:.0f} K to spare).")
    if S["crashed"]:
        bad.append(f"Crash: {S['crash_reason'] or 'ground impact'}.")
    elif S["landed"]:
        good.append("You landed safely.")
    if S["soc_end"] < 0.2:
        bad.append(f"The battery was nearly empty ({100 * S['soc_end']:.0f} % left).")
    else:
        good.append(f"{100 * S['soc_end']:.0f} % of the battery was left.")
    if S["E_Wh"] > 0:
        f_thr = S["E_thrust"] / (S["E_Wh"] * 3600)
        (good if f_thr >= 0.35 else bad).append(f"{100 * f_thr:.0f} % of the battery energy became thrust work; "
                                                 f"{S['Q_total'] / 3600:.2f} Wh became heat in the battery, ESC and motor.")
    c1, c2 = st.columns(2)
    with c1:
        ui.callout("next", "What went well", "<br>".join(good) or "Not much this time: see the panel on the right.")
    with c2:
        ui.callout("warn" if bad else "tip", "What limited you", "<br>".join(bad) or "Nothing serious. Push harder next time: "
                   "a hotter day or a heavier payload will show you where the limits are.")
    st.plotly_chart(flight_sankey(rec["replay"]["state"]), config=pcfg(), width="stretch", key=f"sum_sk_{rec['id']}")
    if S["margin"] < 15:
        nm, what = SUGGEST[S["worst"]]
        nxt = f"The {nm} ran closest to its limit. Open <b>Change one decision</b> and re-fly this flight with {what}."
    elif S["soc_end"] < 0.3:
        nxt = "The battery ran low. Open <b>Change one decision</b> and re-fly this flight with a bigger battery."
    else:
        nxt = "Plenty of margin. Open <b>Change one decision</b> and try a hotter day (+25 K) to see how much your cooling can take."
    ui.callout("what", "Next", nxt)


def _cmp_table(rows):
    h = "".join(f"<tr><td>{r['label']}</td><td>{r['before']:,.{r['dec']}f} {r['unit']}</td><td>{r['after']:,.{r['dec']}f} {r['unit']}</td>"
                f"<td class='{'' if r['good'] is None else ('g' if r['good'] else 'b')}'>"
                f"{'' if abs(r['delta']) < 10 ** (-r['dec']) / 2 else ('▲ ' if r['delta'] > 0 else '▼ ')}"
                f"{abs(r['delta']):,.{r['dec']}f} {r['unit']}</td></tr>" for r in rows)
    st.markdown(f"<table class='at-cmpt'><tr><th></th><th>Your flight</th><th>Re-run</th><th>Change</th></tr>{h}</table>",
                unsafe_allow_html=True)


def render_whatif(rec, S):
    st.markdown("Re-fly **exactly the same stick and throttle inputs** with one thing changed. The Python engine recalculates "
                "the whole flight, step by step, so you see what that one decision really does.")
    dec = st.radio("What do you want to change?", list(whatif.PART_DECISIONS) + whatif.OTHER_DECISIONS, horizontal=True, key="wi_dec")
    if dec in whatif.PART_DECISIONS:
        slot = whatif.PART_DECISIONS[dec]
        cur = rec["build"][slot]
        opts = [k for k in CATALOG[slot] if k != cur]
        val = st.selectbox(f"New {dec.lower()} (now: {CATALOG[slot][cur]['name']})", opts,
                           format_func=lambda k: CATALOG[slot][k]["name"], key=f"wi_{slot}")
    elif dec == "Payload":
        pmax = float(CATALOG["fuselage"][rec["build"]["fuselage"]]["payload_max"])
        val = st.slider("Payload [kg]", 0.0, pmax, min(pmax, float(rec["build"].get("payload_kg") or 0.0) + 0.5), 0.05, key="wi_pay")
    elif dec == "Day temperature":
        val = st.slider("Day temperature vs standard, ISA ΔT [K]", -30, 35, int(min(35, float(rec["env"].get("dT", 0)) + 25)), 1, key="wi_dt")
    else:
        val = st.slider("Cooling effectiveness [%]", 5, 100, 50, 5, key="wi_cf") / 100.0
    if st.button("Re-run this flight with the change", type="primary", key="wi_go"):
        with st.spinner("Re-flying in the Python engine…"):
            try:
                res = whatif.rerun(rec, dec, val)
            except ValueError as e:
                res = None
                st.error(f"Cannot re-run: {e}")
        if res:
            ss.whatif = dict(fid=rec["id"], label=res["label"], note=res["note"], sum=whatif.summary(res["rep"], res["p"]),
                             data={k: res["rep"]["data"][k] for k in ("t", "agl", "Tb", "Te", "Tm")},
                             lims=dict(Battery=res["p"]["T_lim_b"], ESC=res["p"]["T_lim_e"], Motor=res["p"]["T_lim_m"]))
    W = ss.get("whatif")
    if not W or W["fid"] != rec["id"]:
        return
    ui.callout("changed", "What changed", W["label"] + (f"<br>{W['note']}" if W["note"] else ""))
    rows = whatif.compare_rows(S, W["sum"])
    _cmp_table(rows)
    key_rows = [r for r in rows if r["good"] is not None]
    if key_rows:
        better = [r["label"].lower() for r in key_rows if r["good"]]
        worse = [r["label"].lower() for r in key_rows if not r["good"]]
        st.markdown(("**Better:** " + ", ".join(better) + ".  " if better else "") + ("**Worse:** " + ", ".join(worse) + "." if worse else ""))
    nm = W["sum"]["worst"]
    col = {"Battery": "Tb", "ESC": "Te", "Motor": "Tm"}[nm]
    c1, c2 = st.columns(2)
    c1.plotly_chart(line(d["t"], {"Your flight": d[col] - K0}, f"{nm} temperature", "t [s]", "°C",
                         hlines=[(W["lims"][nm], "limit", "#ff6a3d")]).add_scatter(x=W["data"]["t"], y=W["data"][col] - K0, name="Re-run",
                                                                                 line=dict(dash="dot", width=2.2)),
                    config=pcfg(), width="stretch", key="wi_c1")
    c2.plotly_chart(line(d["t"], {"Your flight": d["agl"]}, "Altitude above ground", "t [s]", "m").add_scatter(
        x=W["data"]["t"], y=W["data"]["agl"], name="Re-run", line=dict(dash="dot", width=2.2)), config=pcfg(), width="stretch", key="wi_c2")
    st.caption("Same inputs, different aircraft or weather: the flight path can differ (for example, a heavier aircraft climbs "
               "less with the same stick inputs), so compare the energy and temperatures together with the altitude trace.")

if not ss.flights:
    st.info("No flights recorded yet. Fly a mission or a free flight and end it (land, crash, or press 'End flight → Debrief').")
    st.page_link(ss["_pages"]["flight"], label="Go fly →", icon="✈")
    st.stop()

by_id = {f["id"]: f for f in ss.flights}      # look up by id: the recorder keeps only the most recent flights
ids = list(by_id)
sel = st.selectbox("Flight", ids[::-1], format_func=lambda i: f"#{i} · {by_id[i]['title']} · {by_id[i]['reason']}")
rec = by_id[sel]
if rec["id"] > ss.get("tut_last_flight_id", 0):
    ss.tut_debrief_seen = True                 # tutorial step: the player opened the debrief of a tutorial flight
rep, p, s = rec["replay"], rec["p"], rec["replay"]["state"]
d = rep["data"]
if len(d["t"]) < 2:
    st.warning("This flight is too short to analyse (less than 0.2 s recorded).")
    st.stop()

BASIC = ["Summary", "Change one decision", "Replay (3D + Thermal Vision)", "Temperatures", "Energy"]
MORE = ["Flight data", "Events", "Validation", "Export"]
show_all = ui.eng() or st.toggle("Show all engineering tabs (flight data, events, validation, export)", key="db_all")
tab_names = BASIC + (MORE if show_all else [])
T = dict(zip(tab_names, st.tabs(tab_names)))
SUM = whatif.summary(rep, p)

with T["Summary"]:
    render_summary(rec, SUM)

with T["Change one decision"]:
    render_whatif(rec, SUM)


if "Replay (3D + Thermal Vision)" in T:
    with T["Replay (3D + Thermal Vision)"]:
        st.caption("Scrub the bar or press Play. Press T for Thermal Vision: component colours come from the recorded temperatures.")
        rp = {k: [float(x) for x in d[k]] for k in ("t", "x", "y", "z", "psi", "th", "phi", "V", "agl", "vs", "Tb", "Te", "Tm", "soc",
                                                     "throttle", "I", "V_t", "P_chem", "P_shaft", "T", "D", "Q_batt", "Q_esc",
                                                     "Q_mot", "qob", "qoe", "qom", "T_amb", "rho", "E_chem", "alpha")}
        flight_sim(sid=f"replay-{rec['id']}", params=p, env=rec["env"], start=rec["start"], mission=rec["mission_def"],
                   launch=rec["launch"], settings=dict(invert=ss.settings.get("invert", False), quality=ss.settings.get("quality", "auto"),
                                 thermal_scale=ss.settings.get("thermal_scale", "fixed"), t_min=ss.settings.get("t_min", 0),
                                 t_max=ss.settings.get("t_max", 120)),
                   replay=rp, geo=garage.geometry(rec["build"], rec.get("livery")), key=f"replay_{rec['id']}")

if "Flight data" in T:
    with T["Flight data"]:
        t = d["t"]
        c1, c2 = st.columns(2)
        c1.plotly_chart(line(t, {"Altitude AGL [m]": d["agl"]}, "Altitude", "t [s]", "m"), config=pcfg(), width="stretch")
        c2.plotly_chart(line(t, {"Airspeed": d["V"], "Vertical speed": d["vs"]}, "Speed", "t [s]", "m/s"), config=pcfg(), width="stretch")
        c1.plotly_chart(line(t, {"Chemical P": d["P_chem"], "Shaft P": d["P_shaft"], "Thrust power T·V": d["T"] * d["V"]},
                             "Power chain", "t [s]", "W"), config=pcfg(), width="stretch")
        c2.plotly_chart(line(t, {"Current": d["I"], "Terminal voltage": d["V_t"]}, "Battery electrical state", "t [s]", "A / V"),
                        config=pcfg(), width="stretch")
        fig = go.Figure(go.Scatter(x=d["x"], y=-d["z"], mode="lines", line=dict(color="#38c6f4", width=2.5), name="track"))
        fig.add_shape(type="rect", x0=-9, x1=9, y0=0, y1=300, line=dict(color="#ffb020"), fillcolor="rgba(255,176,32,.15)")
        for r in rec["mission_def"].get("rings", []):
            fig.add_trace(go.Scatter(x=[r["x"]], y=[-r["z"]], mode="markers", marker=dict(size=12, symbol="circle-open", color="#5dff9b"),
                                     showlegend=False))
        fig.update_layout(title="Ground track (north up; runway in amber)", xaxis_title="east [m]", yaxis_title="north [m]", height=420,
                          yaxis=dict(scaleanchor="x"))
        st.plotly_chart(fig, config=pcfg(), width="stretch")

if "Temperatures" in T:
    with T["Temperatures"]:
        t = d["t"]
        hl = [(p["T_lim_b"], "battery limit", "#ff6a4a"), (p["T_lim_e"], "ESC limit", "#ffb020")]
        st.plotly_chart(line(t, {"Battery": d["Tb"] - K0, "ESC": d["Te"] - K0, "Motor": d["Tm"] - K0, "Ambient": d["T_amb"] - K0},
                             "Component temperatures (lumped models)", "t [s]", "°C", hlines=hl, height=380), config=pcfg(), width="stretch")
        st.plotly_chart(line(t, {"Q_gen battery (I²R)": d["Q_batt"], "Q_out battery": d["qob"], "Q_gen ESC": d["Q_esc"],
                                 "Q_out ESC": d["qoe"], "Q_gen motor": d["Q_mot"], "Q_out motor": d["qom"]},
                             "Heat generated vs. heat rejected by convection", "t [s]", "W",
                             dash={"Q_out battery": "dot", "Q_out ESC": "dot", "Q_out motor": "dot"}), config=pcfg(), width="stretch")
        st.caption("When the dotted line (rejection) is below the solid line (generation) the component is heating up: "
                   "m c dT/dt = Q̇_gen − hA(T − T∞).")
        i = st.slider("Inspect time [s]", 0.0, float(t[-1]), float(t[-1]), 0.1, key="db_ti")
        k = int(np.searchsorted(t, i)) if i < t[-1] else len(t) - 1
        hA_e = d["qoe"][k] / max(d["Te"][k] - d["T_amb"][k], 1e-6)
        lumped_math("ESC", p["mc_esc"], d["Q_esc"][k], hA_e, d["Te"][k], d["T_amb"][k], key="db_esc")

if "Energy" in T:
    with T["Energy"]:
        E = s["E_chem"]
        Qb, Qe, Qm = s["Q_b"], s["Q_e"], s["Q_m"]
        W_sh, E_T, E_pl = s["W_shaft"], s["E_thrust"], s["E_prop_loss"]
        rows = [
            dict(CV="Battery", In="chemical energy " + f"{E / 1e3:.3f} kJ", Out=f"electrical {(E - Qb) / 1e3:.3f} kJ + heat {Qb / 1e3:.3f} kJ",
                 Residual=f"{(E - (E - Qb) - Qb):.2e} J"),
            dict(CV="ESC", In=f"electrical {(E - Qb) / 1e3:.3f} kJ", Out=f"to motor {(E - Qb - Qe) / 1e3:.3f} kJ + heat {Qe / 1e3:.3f} kJ", Residual="0 (by construction)"),
            dict(CV="Motor", In=f"electrical {(E - Qb - Qe) / 1e3:.3f} kJ", Out=f"shaft {W_sh / 1e3:.3f} kJ + heat {Qm / 1e3:.3f} kJ",
                 Residual=f"{(E - Qb - Qe - Qm - W_sh):.2e} J"),
            dict(CV="Propeller (SSSF, KE)", In=f"shaft {W_sh / 1e3:.3f} kJ", Out=f"thrust work {E_T / 1e3:.3f} kJ + slipstream KE/profile {E_pl / 1e3:.3f} kJ",
                 Residual=f"{(W_sh - E_T - E_pl):.2e} J"),
        ]
        st.markdown("**Component energy balances (each is its own CV; heat generated stays as stored energy until convected away)**")
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        # Sankey
        lab = ["Battery chemical", "Battery heat (I²R)", "ESC heat", "Motor heat", "Shaft work", "Thrust work", "Propeller losses (KE)"]
        fig = go.Figure(go.Sankey(node=dict(label=lab, color=["#ffb020", "#ff6a4a", "#ff6a4a", "#ff6a4a", "#38c6f4", "#5dff9b", "#c9a0ff"], pad=18),
                                  link=dict(source=[0, 0, 0, 0, 4, 4], target=[1, 2, 3, 4, 5, 6],
                                            value=[max(Qb, 1e-9), max(Qe, 1e-9), max(Qm, 1e-9), max(W_sh, 1e-9), max(E_T, 1e-9), max(E_pl, 1e-9)])))
        sankey_tint(fig).update_layout(title="Where the battery energy went (kJ scale)", height=360)
        st.plotly_chart(fig, config=pcfg(), width="stretch")
        # whole-aircraft mechanical ledger
        m = p["mass"]
        V0 = 0.0
        KE = 0.5 * m * (s["vx"] ** 2 + s["vy"] ** 2 + s["vz"] ** 2)
        st.markdown("**Whole aircraft (mechanical energy, closed system moving through air):**")
        st.latex(r"\Delta KE + \Delta PE = W_{thrust} + W_{drag} + W_{lift,side} + W_{friction} \quad(\text{work of each force on the CV})")
        dPE = -s["W_grav"]
        lhs = KE + dPE
        rhs = s["E_thrust"] + s["W_drag"] + s["W_aero_other"] + s["W_fric"]
        st.markdown(f"ΔKE = {KE / 1e3:.3f} kJ, ΔPE = {dPE / 1e3:.3f} kJ, W_thrust = {s['E_thrust'] / 1e3:.3f} kJ, "
                    f"W_drag = {s['W_drag'] / 1e3:.3f} kJ, W_lift/side = {s['W_aero_other'] / 1e3:.3f} kJ, W_friction = {s['W_fric'] / 1e3:.3f} kJ.")
        if rec["launch"]:
            st.caption(f"The catapult added {0.5 * m * rec['launch']['v'] ** 2 / 1e3:.3f} kJ of kinetic energy at release "
                       "(pneumatic boundary work from the Category 6 tank); it is not included in the in-flight work terms.")
        res = lhs - rhs - (0.5 * m * rec['launch']['v'] ** 2 if rec["launch"] else 0.0)
        st.markdown(f"Residual (LHS − RHS) = **{res:.1f} J** ({abs(res) / max(abs(lhs), abs(rhs), 1.0):.2%} of the largest term). "
                    "Ground contact (landing impact, kinematic constraints that remove the normal velocity) is the main source of any residual.")

if "Events" in T:
    with T["Events"]:
        evs = rec["log"].get("events", [])
        if evs:
            st.dataframe(pd.DataFrame(evs, columns=["t [s]", "type", "event"]), hide_index=True, width="stretch")
        pev = rep["events"]
        if pev:
            st.markdown("**Events found by the Python replay:**")
            st.dataframe(pd.DataFrame(pev, columns=["t [s]", "type", "event"]), hide_index=True, width="stretch")
        st.caption(f"Flight ended: {rec['reason']}. Rings passed (Python replay): {rep['rings_passed']}.")

if "Validation" in T:
    with T["Validation"]:
        st.markdown("**Browser (JavaScript) simulation vs. authoritative Python replay** at common 10 Hz sample times:")
        cmp_ = rec.get("compare")
        if cmp_:
            st.dataframe(pd.DataFrame([dict(Quantity=k, **{"Max |difference|": v["max_abs"], "Unit": v["unit"],
                                                            "Relative to max value": v["max_abs"] / max(v["scale"], 1e-12)})
                                       for k, v in cmp_.items()]), hide_index=True, width="stretch")
            st.caption("Both implementations integrate the same equations with the same fixed step (1/120 s); differences arise only "
                       "from floating-point library differences and grow slowly with time (chaotic sensitivity of flight dynamics).")
        else:
            st.info("No browser samples to compare (flight shorter than one sample).")

if "Export" in T:
    with T["Export"]:
        df = pd.DataFrame({k: d[k] for k in KEYS})
        st.download_button("Download flight data (CSV, SI units)", df.to_csv(index=False).encode(), f"aerotherm_flight_{rec['id']}.csv",
                           "text/csv")
        st.dataframe(df.head(50), hide_index=True, width="stretch")
