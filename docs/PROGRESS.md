# Progress log

Status of each phase of `PROJECT_PLAN.md`. A feature is listed as done only after it was verified: test, live
validation run, or browser check. The verification is named on each line.

## Phase 0: scaffold and feasibility spike (done)
- Streamlit 1.68 bidirectional components (v2 API) with no build step; Three.js r170 vendored in `static/vendor`.
- Spike: controllable aircraft in the browser; input log returned to Python and replayed. Verified in headless
  Chrome on the GPU.

## Phase 1: Category 6 engine (done)
- Compressor (SSSF, isentropic efficiency, P₂ = P_tank + ΔP_line, r < 1 bypass); aftercooler (ε model); tank
  (USUF ODE with wall hA); orifice (choked and unchoked); throttle (isenthalpic); catapult (6-state ODE); exergy Φ and
  ψ kept separate from U.
- Validation suite: 51/51 checks.
  - Analytic solutions; course examples X4, Ex. 5 and sample 15.
  - Post-processed mass and energy balances.
  - LSODA vs RK4; dt-halving order; limiting cases.

## Phase 2: Thermo Lab (done)
- Animated P&ID with Thermal Vision; graphs; USUF energy and mass balance; steady vs transient; Show Me the Math;
  Mission 2; catapult launch tab.
- Verified: AppTest; browser (SVG animator rendered, screenshots 03 and 04).

## Phase 3: aircraft engine and Hangar (done)
- Engine: ISA atmosphere; battery with linear OCV and quadratic current solve; ESC and motor losses; actuator-disk
  propeller CV; lumped thermal models; aerodynamics with stall.
- Hangar: drag-and-drop SVG with snap slots; five presets, one an intentional CG-fix exercise; pre-flight
  checklist; thermal preview.
- Verified: pytest; browser drag test (motor and battery drops change mass and CG; AFT battery fails the CG check
  as it should).

## Phase 4: flight simulator, recorder, missions (done)
- Flight: 60 Hz browser mirror with keyboard, throttle lever and joystick; 11 instruments; 4 cameras; Thermal
  Vision; X-Ray; exploded view; checkpoints; catapult.
- Recorder: authoritative Python replay; JS-vs-Python agreement (max relative difference 2.6 × 10⁻⁷ over
  1230 steps); energy ledger; CSV export.
- Missions M1 and M3–M7: each flown by a scripted pilot (`engine/autopilot.py`, verification only). All succeed,
  and every replay is bit-identical:

| Plan | Score | Time |
|---|---|---|
| M1 | 85.3 | 142.7 s |
| M3, 1 kg | 66.1 | |
| M3, 2 kg cargo | 86.1 | |
| M4 | 74.8 | 80.2 s |
| M5, full power / managed | 68.7 / 69.3 | |
| M6 | 92.0 | 282.8 s |
| M7 | 76.7 | |

- M2: 27 of 480 strategies in a sweep succeed. Best: score 76.8 with 5.76 kJ.

## Phase 5: investigations, demo, polish (done)
- Inv 1–8 run by `investigations/run_all.py`, which writes CSV, PNG and `observations.json`. Every observation sentence
  is computed from the data.
- Corrections made after inspecting the data:
  - Inv 3: the tank-pressure sag after cut-off is non-monotonic in hA. It is worst near hA = 0.5 W/K and does not
    simply shrink as cooling increases.
  - Inv 8: least climb energy is at throttle 0.7, not full throttle.
  - M5: limits are not reached in a short flight, because the thermal time constants are 4–8 min.
- Demo screen and Learn modules (7). AppTest: 13/13 screens with 0 exceptions.

## Phase 6: deliverables (done)
- `docs/`: THERMODYNAMIC_MODEL, VALIDATION (generated), REQUIREMENTS_CHECKLIST, PROJECT_PLAN, PROGRESS, DEPLOY.
- `report/AEROTHERM_Report.docx` (MLA), `presentation/AEROTHERM.pptx`, `submission/AEROTHERM_source_code.pdf`,
  `submission/screenshots/`.

## 16 Dec 2026: memory incident and fixes (done)
- An orphaned development run of an old validation check grew to about 45 GB overnight. Cause: the solver stalled
  at the √ΔP orifice singularity and stored dense output without bound.
- The same failure was reachable from the Lab's catapult sliders in 89 of 288 extreme combinations.
- Fixed with a solver work budget, orifice regularisation, a shuttle-stop event, temperature-validity limits, UI
  error handling, and caps on Free Flight length and stored flights.
- Verified: all 288 catapult extremes and 13 fill extremes complete; validation 51/51; pytest 105; AppTest 13/13.
- Full analysis in `INCIDENT_MEMORY.md`.

## Open items and honest notes
- **Not published.** Nothing has been pushed to GitHub or deployed to Streamlit Cloud. `docs/DEPLOY.md` lists the
  manual steps for when the author decides to.
- **Headless test artifact.** Automated headless Chrome sometimes stopped responding to the driver after 5–10 s on
  heavier screens. Retries succeeded. Please confirm smooth operation in a normal browser before the demo.
- **Validation scope.** Validation is analytical, numerical and against course examples, not experimental.
- **Deferred by plan.** Other aircraft types, Brayton, Rankine and refrigeration labs, and more environments.
