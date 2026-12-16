"""INVESTIGATIONS: eight parameter studies run live on the engine; conclusions are generated from the results."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from investigations.studies import META
from viz import cached, ui
from viz.format import badges
from viz.plots import line, config as pcfg

ui.page_header("Investigations", "Eight parameter studies run on the engine, each written up as question, "
               "hypothesis, method, results, observations and limitations.")
st.markdown(badges("sssf", "trans", "course") + "&nbsp; Each study follows the engineering method: question → hypothesis → "
            "variables → method → results → observations computed from the results → explanation → limitations.",
            unsafe_allow_html=True)


run = cached.investigation       # shared with the Professor Demo (one run per study per server)


PLOTS = {
    1: ("P_cut [kPa]", [["T2,max [°C]"], ["W_elec [kJ]"], ["W per g [J/g]"], ["eta_II"]]),
    2: ("eta_s", [["T2,max [°C]"], ["W_elec [kJ]", "Phi stored [kJ]"], ["eta_II"]]),
    3: ("hA [W/K]", [["T at cut-off [°C]"], ["m stored [g]"], ["P at 180 s [kPa]"], ["t_fill [s]"]]),
    6: ("payload [kg]", [["V_stall [m/s]", "V_best_end [m/s]"], ["P_chem cruise [W]"], ["endurance [min]"]]),
    8: ("throttle", [["time to 100 m [s]"], ["E_chem [kJ]"], ["I [A]"]]),
}
LIMITS = {
    1: "Quasi-steady compressor (P₂ = P_tank); constant c_p; the motor efficiency is a constant; no valve dynamics.",
    2: "η_s is constant over the fill; real compressors' efficiency varies with pressure ratio and speed.",
    3: "Lumped tank (uniform T); a single constant hA represents natural convection inside and outside the wall; wall heat capacity neglected.",
    4: "Positive-displacement compressor with prescribed ṁ (clearance 0 here); real ṁ falls with pressure ratio (try clearance c in the Lab).",
    5: "Effectiveness model T₃ = T₂ − ε(T₂ − T_c) with constant ε and coolant at ambient; no aftercooler pressure drop.",
    6: "Quasi-steady level flight, parabolic drag polar, ideal actuator-disk propeller with a constant profile factor.",
    7: "Steady-state lumped temperatures; forced-convection hA ∝ V^0.8 with representative coefficients; no radiation.",
    8: "Quasi-steady climb at constant speed (1.3 V_stall); temperatures from the exact solution of the lumped ODE at constant Q̇.",
}

k = st.radio("Investigation", list(META), format_func=lambda i: META[i]["title"], horizontal=False, key="inv_pick")
M = META[k]
c1, c2 = st.columns([1.2, 1])
with c1:
    st.markdown(f"### {M['title']}")
    st.markdown(f"**Question.** {M['question']}  \n**Hypothesis (stated before running).** {M['hypothesis']}")
with c2:
    st.markdown(f"**Independent variable:** {M['indep']}  \n**Dependent variables:** {M['dep']}  \n**Controlled:** {M['const']}  \n"
                f"**Method:** sweep the independent variable, run the full engine model for each value (Category 6: "
                f"solve_ivp transient fill; aircraft: quasi-steady models), tabulate and plot.")

res, obs = run(k)
if k == 5:
    da, db = res
    t1, t2 = st.tabs(["(a) Fixed fill duration (30 s)", "(b) Fixed target pressure (800 kPa)"])
    with t1:
        cc = st.columns(3)
        for c, y in zip(cc, ["P at 30 s [kPa]", "T at 30 s [°C]", "m stored [g]"]):
            c.plotly_chart(line(da["eps"], {y: da[y]}, y, "aftercooler effectiveness ε", y, height=300), config=pcfg(), width="stretch")
        st.dataframe(da.round(3), hide_index=True, width="stretch")
    with t2:
        cc = st.columns(3)
        for c, y in zip(cc, ["t_fill [s]", "m stored [g]", "P at 180 s [kPa]"]):
            c.plotly_chart(line(db["eps"], {y: db[y]}, y, "aftercooler effectiveness ε", y, height=300), config=pcfg(), width="stretch")
        st.dataframe(db.round(3), hide_index=True, width="stretch")
    csv = pd.concat([da.assign(case="fixed duration"), db.assign(case="fixed target")]).to_csv(index=False)
elif k == 4:
    df = res
    cc = st.columns(2)
    for c, y in zip(cc, ["t_fill [s]", "T_tank,max [°C]"]):
        ys = {f"P0 = {p0:.0f} kPa": df[df["P0 [kPa]"] == p0][y].values for p0 in sorted(df["P0 [kPa]"].unique())}
        c.plotly_chart(line(sorted(df["m_dot [g/s]"].unique()), ys, y, "ṁ [g/s]", y, height=320), config=pcfg(), width="stretch")
    st.dataframe(df.round(3), hide_index=True, width="stretch")
    csv = df.to_csv(index=False)
elif k == 7:
    df = res
    cc = st.columns(3)
    for c, y in zip(cc, ["T_ESC [°C]", "T_motor [°C]", "T_batt [°C]"]):
        ys = {cool: df[df.cooling == cool][y].values for cool in df.cooling.unique()}
        hl = [(float(df["ESC limit [°C]"].iloc[0]), "ESC limit", "#ff6a4a")] if y == "T_ESC [°C]" else None
        c.plotly_chart(line(sorted(df["ISA dT [K]"].unique()), ys, y + " (full throttle, steady)", "ISA ΔT [K]", y, height=320, hlines=hl),
                       config=pcfg(), width="stretch")
    st.dataframe(df.round(2), hide_index=True, width="stretch")
    csv = df.to_csv(index=False)
else:
    df = res
    x, groups = PLOTS[k]
    cc = st.columns(len(groups))
    for c, g in zip(cc, groups):
        c.plotly_chart(line(df[x], {y: df[y] for y in g}, " / ".join(g), x, g[0] if len(g) == 1 else "", height=300),
                       config=pcfg(), width="stretch")
    st.dataframe(df.round(3), hide_index=True, width="stretch")
    csv = df.to_csv(index=False)

st.markdown("#### Observations (computed from the results above)")
for o in obs:
    st.markdown(f"- {o}")
st.markdown(f"**Limitations.** {LIMITS[k]}")
st.download_button("Download results (CSV)", csv.encode(), f"aerotherm_investigation_{k}.csv", "text/csv")
st.caption("Plots: use the camera icon on each chart to export a high-resolution PNG. "
           "All runs: `PYTHONPATH=. python investigations/run_all.py` regenerates every table and figure.")

ui.next_step("Want to try a study yourself? Change one setting at a time in the Experiment Lab.", "lab", "Lab")
