"""ENGINEERING VALIDATION: analytical solutions, course worked examples, conservation, convergence, limiting cases."""
from __future__ import annotations


import pandas as pd
import streamlit as st

from viz import cached, ui
from viz.format import badges

ui.page_header("Engineering Validation", "Check that the simulation is right: every check below runs live against "
               "the same engine the game uses.")
st.markdown(badges("course", "trans", "sssf") + "&nbsp; Every check below is executed live against the same engine the app "
            "uses. Expected values come from closed-form solutions, AME 310 worked examples (Borgnakke & Sonntag notation), "
            "the 1976 U.S. Standard Atmosphere, or independent numerical methods.", unsafe_allow_html=True)


_run = cached.validation         # shared with the Professor Demo (one run per server)


rows, dt = _run()
df = pd.DataFrame(rows)
npass = int(df["passed"].sum())
st.metric("Checks passed", f"{npass} / {len(df)}", help=f"Suite run time {dt:.1f} s")
if npass < len(df):
    st.error("Some checks failed; see the table (failures are shown, never hidden).")
cats = ["All"] + sorted(df["category"].unique())
cat = st.selectbox("Category", cats)
view = df if cat == "All" else df[df["category"] == cat]
show = view.rename(columns={"name": "Check", "category": "Category", "relation": "Relation", "expected": "Expected",
                            "calculated": "Calculated", "tol": "Tolerance", "tol_type": "Tol. type", "passed": "Pass",
                            "explanation": "Explanation", "kind": "Kind", "units": "Units"})
st.dataframe(show, hide_index=True, width="stretch", height=520)
st.download_button("Download validation table (CSV)", df.to_csv(index=False).encode(), "aerotherm_validation.csv", "text/csv")
with st.expander("Tolerance policy"):
    import engine.validation as v
    st.markdown(v.__doc__ or "")
st.caption("If you change engine code, rerun: `PYTHONPATH=. pytest -q` runs the same suite plus input-validation tests.")

ui.next_step("The model checks out. See what it predicts in the parameter studies.", "investigations", "Investigations")
