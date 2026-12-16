# Requirements checklist: AME 310 Advanced Interactive Project (Category 6)

Every row maps one requirement from the AME 310 Fall 2026 project instructions to where it is met in AEROTHERM and how it
was verified. Status key:
- **Done**: implemented and verified.
- **Partial**: implemented with a stated limitation.
- **Open**: not done.

Verification methods:
- **pytest**: the automated test suite (287 tests).
- **suite**: `engine/validation.py` (51 checks).
- **AppTest**: `streamlit.testing.v1` run of every screen (0 exceptions).
- **browser**: headless Chrome (Playwright) on the real GPU.
- **run_all**: `investigations/run_all.py`.

## Part F: combination of SSSF devices and transient systems

| Requirement | Where | Status | Verified by |
|---|---|---|---|
| At least one SSSF device combined with a transient process | Compressor (SSSF) → aftercooler (SSSF HX) → rigid tank (transient USUF CV) → launch cylinder (closed system) | Done | suite, pytest |
| Adjustable inlet P and T, ṁ, device conditions, heat transfer, initial tank state, duration, efficiencies | Experiment Lab control console (compressor η and ṁ, aftercooler ε, wall hA, pressure switch and stop pressure, day temperature, launch/vent valve) + Engineering Details › All rig settings (every input: inlet state, tank volume and initial state, line loss, heater/cooler, run time, vent) | Done | AppTest, browser (keyboard and mouse on the console sliders) |
| SSSF device performance, transient P and T, mass accumulation, Q and W, energy stored, overall performance over time | Lab KPI row, animated P&ID read-outs and instrument panel, Engineering Details › Detailed graphs and Mass & energy balance | Done | suite (balances), browser, screenshots 03/04 |
| Integrated system diagram + animation of mass and energy transfer | Lab rig (animated SVG P&ID: particle speed ∝ ṁ, arrow width ∝ power and heat rate, Thermal Vision, dial gauges and status lamps, changed device highlighted) | Done | browser (mid-fill status, lamps, highlight boxes), screenshot 03 |
| Operating conditions of individual SSSF components | P&ID click-to-inspect; Show Me the Math per device | Done | AppTest |
| P and T histories, mass vs time | Lab › Engineering Details › Detailed graphs | Done | AppTest |
| Energy balance display | Lab › Engineering Details › Mass & energy balance (USUF terms, residuals, energy-flow Sankey) | Done | suite, screenshot 04 |
| Comparison between steady-flow operation and transient behaviour | Lab › Engineering Details › SSSF vs transient | Done | AppTest |
| Clearly distinguish steady-flow components from transient CVs | "SSSF CV" (cyan dashed) vs "TRANSIENT CV" (amber) boxes in P&ID; SSSF/transient badges in Engineering mode; X-Ray in flight | Done | screenshot 03, 07 |
| Game challenges: target tank condition, pressure within time limit, minimise energy, respect limits, optimise | Mission 2 "Under Pressure" (fill within 45 s, hold ≥ 640 kPa at 105 s, T₂ ≤ 300 °C, score on η_II, T₂ margin, energy) | Done | pytest (good and poor strategies), 480-strategy sweep: 27 succeed |

## Section 3: game-based interface

| Requirement | Where | Status | Verified by |
|---|---|---|---|
| 3.1 Main menu | Game-style main menu with a 3D hangar scene and four modes (Start Campaign, Build Your Aircraft, Free Flight, Interactive Lessons); Engineering Center hub for the lab, tunnel, comparison, investigations, validation, documents and the Professor Demo; Beginner/Engineering switch; first-assignment tutorial | Done | AppTest (all pages), browser sweep, screenshot 01 |
| 3.2 Equipment operation: valves, start/stop compressor, heating and cooling, inlet conditions, ṁ, start/pause/reset | Lab console: pressure switch, stop pressure, vent/launch valve, aftercooler fan, motor speed (ṁ), Undo/Reset; All rig settings: max run time, external heater/cooler, inlet state; animator Play/Pause/Reset/Speed/scrub; click-to-inspect devices; flight: motor arm, brakes, flaps, catapult, pause menu | Done | browser |
| Changes reflected visually | P&ID animation, Thermal Vision colours, 3D aircraft | Done | browser |
| 3.3 Mission mode | 7 missions (M1 First Flight, M2 Under Pressure, M3 ADT Payload, M4 Air Race, M5 Desert Heat + Cooling Failure, M6 Endurance, M7 Emergency Glide) | Done | pytest: every flight mission flown by a scripted pilot, replay bit-identical (`investigations/mission_verification.json`) |
| 3.4 Free-play mode | Lab (no mission), Free Flight, Wind Tunnel, Hangar | Done | AppTest |
| 3.5 Comparison of ≥ 2 cases (P, T, m, V, energy, work, efficiency, performance) | Compare screen: one-variable What-If, saved lab cases, saved aircraft builds | Done | AppTest |
| 3.6 Performance feedback with engineering-based scores; warnings for limits and invalid input | Mission score rows (each with formula); lab warnings (discharge T over limit, r < 1, invalid η) and OVER LIMIT lamp; What Changed explanations computed from the before/after runs; guided experiments check the player's prediction against the simulation; flight coach; debrief (what went well, what limited you); hangar pre-flight checklist (CG range, ESC current, T/W) | Done | pytest `test_inputs_and_limits.py`, `test_labexp.py` |

## Sections 4 to 6: assumptions, numerics, validation

| Requirement | Where | Status | Verified by |
|---|---|---|---|
| Assumptions identified for each application | `docs/THERMODYNAMIC_MODEL.md`; assumptions shown in each Show Me the Math panel | Done | review |
| Python; model separate from GUI; modules by function | `engine/` (pure Python, no Streamlit import) vs `screens/`, `components/`, `viz/`; `game/` for missions | Done | no Streamlit import anywhere in `engine/` (checked by grep) |
| Numerical methods appropriate | SciPy `solve_ivp` (DOP853, rtol 1e-10, split at every event) for the tank fill; LSODA (rtol 1e-9) with an end-of-stroke event for the catapult; independent fixed-step RK4; closed form where exact; hard work limits on every solve | Done | suite: solver-vs-solver agreement, dt-halving observed order |
| Thermodynamic relations satisfied | Analytic fills (adiabatic, constant inlet + hA), course worked examples reproduced | Done | suite |
| Mass conservation | Post-processed ∫ṁ dt vs Δm (trapezoid on saved fluxes, independent of the ODE state) | Done | suite |
| Energy conservation | USUF residual, SSSF device balances, ESC → motor → shaft chain, flight mechanical ledger | Done | suite, Recorder › Energy ledger |
| Initial conditions consistent | Input validation (P > 0, T > 0, η ∈ (0, 1], ε ∈ [0, 1]) | Done | pytest |
| Stable under solver-setting changes | LSODA vs RK4; dt halving | Done | suite |
| Quantitative validation in the report | Report §6 + `docs/VALIDATION.md` (generated from a live run) | Done | `scripts/make_validation_md.py` |
| Accuracy not sacrificed for visuals | Browser physics is a mirror; Python replays every flight log authoritatively (max relative JS–Python difference 2.6 × 10⁻⁷ in the browser round-trip test) | Done | browser round trip |

## Section 9: deliverables

| # | Deliverable | Location | Status |
|---|---|---|---|
| 1 | Working interactive Python application | `app.py`, `streamlit run app.py` | Done (local); deployment only with the author's permission, see `docs/DEPLOY.md` |
| 2 | Complete, commented source code | repository; `submission/AEROTHERM_source_code.pdf` | Done |
| 3 | Technical report (≥ 4 pages: problem, system, assumptions, numerics, results, discussion, validation, interactive features) | `report/AEROTHERM_Report.docx` | Done |
| 4 | Screenshots of the GUI | `submission/screenshots/` (23 screenshots, regenerated from the current app) | Done |
| 5 | ≥ 5 investigations | 8 (Inv 1–5 Category 6, Inv 6–8 aircraft); `investigations/results/` | Done |
| 6 | Graphs of multiple parameter variations | `investigations/results/inv*.png` | Done |
| 7 | Comparisons of operating conditions | Inv 5 (fixed duration vs fixed target), Compare screen | Done |
| 8 | Quantitative mass and energy conservation validation | `docs/VALIDATION.md`, report §6 | Done |
| 9 | Screenshots of mission modes | screenshots 05–13 (flight, debrief), 14 (campaign), 19–20 (lab console, guided experiment), 21 (Thermal Vision inspector), 22 (lesson), 23 (Professor Demo) | Done |
| 10 | Presentation | `presentation/AEROTHERM.pptx` (14 slides); in-app Professor Demo Mode (10 steps, about 5 minutes) | Done |

## Plan-specific items (approved plan rev. 2)

| Item | Status | Note |
|---|---|---|
| Drag-and-drop hangar with snap slots | Done | 3D builder: parts dragged onto glowing attach points (or installed with one click), animated snap; numbers from the engine. Verified in browser (drag-and-drop and Install) |
| Controllable 3D flight, keyboard + throttle lever + joystick, instruments, cameras, checkpoints | Done | Verified in browser at 60 fps on GPU |
| Thermal Vision in Lab, Flight and Replay | Done | screenshots 03, 06, 21 (component inspector), debrief replay tab |
| Engineering X-Ray, Show Me the Math, Learn | Done | screenshots 07, 17, 22 (14 interactive lessons) |
| Corrections A–G (U ≠ launch energy, P₂ assumption, battery, propeller CV, throttle vs nozzle, independent checks, SI) | Done | `docs/THERMODYNAMIC_MODEL.md` |
| Course materials alignment (notation, sign convention, six-step method) | Done | Course examples X4, Ex. 5, sample 15 reproduced in suite |
| Deferred extras (other aircraft types, cycle labs, more environments) | Not started | Deferred by the approved plan, not removed |

## Phase 2 (game redesign) additions

| Item | Status | Verified by |
|---|---|---|
| Memory bounded by design (solver work limits, fixed-size caches, 25 kept flights with compact input logs, 50 saved lab cases) | Done | pytest (compact log replays bit-identically, > 3× smaller); browser soak, 6 rounds: server levelled at 209–217 MB |
| Beginner / Engineering modes; one objective per screen; next-step strip | Done | AppTest (both modes), browser sweep (17 pages, 0 clipped buttons, 0 JS errors) |
| Experiment Lab: console, What Changed, Undo/Reset, 6 guided experiments, Engineering Details | Done | `tests/test_labexp.py` (20 tests), AppTest, browser |
| 14 interactive lessons; flight coach; pause menu; debrief "change one decision" | Done | AppTest, browser |
| Campaign progression and achievements; session save/load keeps garage and progress | Done | `tests/test_state.py`, AppTest |
| Professor Demo Mode (10 preconfigured live scenes, presenter clock) | Done | AppTest (all 10 steps land on the right page), browser |

## Known limitations (stated, not hidden)

- **Not experimentally validated.** Validation is against analytical solutions, textbook and course examples,
  conservation balances and numerical convergence. No physical rig was tested.
- **Educational aircraft model.** Point-mass flight with commanded attitude rates, not 6-DOF. Thermal models are lumped:
  one temperature per component.
- **M5 Desert Heat.** In a 2–3 minute mission the component thermal time constants (≈ 4–8 min) keep temperatures below
  their limits, even with the cooling failure. The mission scores the thermal margin instead. This is reported as a
  finding, not tuned away.
- **Headless browser test artifact.** During automated headless-Chrome testing, the page occasionally stopped
  responding to the test driver after 5–10 s on heavier screens, even with the 3D component disabled. Retries
  succeeded. This has not been seen in a normal interactive browser, but the author should confirm on their own
  machine before the demo.
