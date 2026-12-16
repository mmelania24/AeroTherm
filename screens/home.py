"""HANGAR MENU (home): the game loop and quick start."""
from __future__ import annotations

import streamlit as st

from engine.aircraft import build_params, readiness

ss = st.session_state
st.markdown("""
<div class="at-hero">
  <div class="at-hero-k">AME 310 · CATEGORY 6 · SSSF DEVICES + TRANSIENT SYSTEMS</div>
  <h1>AEROTHERM</h1>
  <p>Build an RC aircraft, charge its pneumatic catapult with a compressor, aftercooler and storage tank, then fly it and
  watch every watt and every degree. Every number comes from a validated thermodynamic model.</p>
</div>""", unsafe_allow_html=True)

loop = [("1", "Build", "Drag parts onto the airframe in the Hangar.", "hangar"),
        ("2", "Charge", "Run the compressor → aftercooler → tank rig in the Thermo Lab.", "lab"),
        ("3", "Launch & fly", "Fire the catapult and fly in 3D. Press T for Thermal Vision.", "flight"),
        ("4", "Missions", "Seven engineering missions with real scores.", "missions"),
        ("5", "Debrief", "Replay, energy ledger, temperatures, export.", "debrief"),
        ("6", "Improve", "Compare builds, run investigations, learn the math.", "investigations")]
cols = st.columns(6)
for c, (n, t, d, pg) in zip(cols, loop):
    with c:
        st.markdown(f'<div class="at-card"><div class="at-num">{n}</div><h4>{t}</h4><p>{d}</p></div>', unsafe_allow_html=True)
        st.page_link(ss["_pages"][pg], label=f"Open {t}")

st.markdown("### Status")
a, b, c = st.columns(3)
try:
    p = build_params(ss.build); ok = all(x[1] for x in readiness(p))
    a.metric("Aircraft", f"{p['mass']:.2f} kg", "ready for pre-flight" if ok else "check the Hangar", delta_color="normal" if ok else "inverse")
except Exception as e:
    a.metric("Aircraft", "incomplete", str(e)[:40], delta_color="inverse")
tk = ss.get("tank_for_launch")
b.metric("Catapult tank", f"{tk['P'] / 1e3:.0f} kPa" if tk else "not charged", tk.get("source", "") if tk else "charge it in the Lab", delta_color="off")
done = sum(1 for m in ss.mission_results.values() if m.get("success"))
c.metric("Missions completed", f"{done} / 7")
st.markdown("### For the professor")
st.markdown("- **Demo Mode** runs a guided five-minute tour of every requirement.\n"
            "- **Validation** executes the full check suite live (analytical solutions, AME 310 worked examples, conservation, convergence).\n"
            "- **Learn** reproduces course worked examples with the engine and explains each model with the course's six-step method.")
st.page_link(ss["_pages"]["demo"], label="Start the 5-minute demo →", icon="🎓")
