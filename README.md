# AEROTHERM — Interactive Aircraft Engineering & Thermodynamics Flight Simulator

AME 310 Engineering Thermodynamics I (USC) · Advanced Interactive Project · **Category 6: SSSF devices + transient systems**

Build an electric RC aircraft by drag-and-drop, charge its pneumatic catapult with a **compressor → aftercooler → storage
tank** system (SSSF devices feeding a transient control volume), launch it, and fly it in a controllable 3D simulator,
with **Thermal Vision** showing component temperatures computed by lumped first-law models. Every number on screen
comes from the Python engine, which is validated against analytical solutions, AME 310 worked examples, conservation
balances and convergence tests (51/51 checks pass).

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```
Open http://localhost:8501 (Safari, Chrome or Firefox). Python 3.11+ is required (developed on Python 3.15 with
Streamlit 1.68). Streamlit serves on your local network as well unless you add `--server.address 127.0.0.1`.
Stop the app with Ctrl+C in the terminal.

## How to play
1. **Main Menu**: choose *Start Campaign*, *Build Your Aircraft*, *Free Flight* or *Interactive Lessons*. The first
   assignment (10 steps, skippable) walks you through build → test → charge the tank → fly → debrief.
2. **Beginner / Engineering** (top bar): the same simulation with two levels of explanation. Beginner mode uses plain
   language and the essential numbers; Engineering mode shows every equation, unit and control volume.
3. **Show Me the Math** (top bar) adds worked solutions with the current numbers in Beginner mode.
4. Flight keys: W/S throttle, arrows pitch and roll, A/D rudder, T Thermal Vision, X Engineering X-Ray, C camera,
   P pause, H help (all listed under Settings & Controls). The on-screen throttle lever and stick work with a mouse.

## What is inside
| Screen | What it does |
|---|---|
| Main Menu | Animated 3D hangar scene, the four main modes, progress, first-assignment tutorial |
| Build Your Aircraft | Drag parts from an illustrated inventory onto glowing attach points of a 3D aircraft (or Install with one click); live mass, CG, T/W, stall speed and endurance from the engine; exploded and see-through views; pre-flight checklist |
| My Aircraft | Garage of saved aircraft; the active aircraft is used by the Lab, Free Flight, the Campaign and the Wind Tunnel |
| Experiment Lab | Category 6 rig (compressor → aftercooler → tank → launch valve): control console, animated P&ID with instrument panel and Thermal Vision, click-to-inspect devices, *What Changed* explanations computed from the before/after runs, Undo/Reset, 6 guided experiments (set up → predict → change → see why), Engineering Details (equations with substitutions, USUF mass and energy balance, graphs, SSSF vs transient, assumptions and solver), Mission 2, catapult launch, saved cases |
| Free Flight | Three.js 3D flight simulator: keyboard, throttle lever and joystick, instruments, chase/cockpit/external-orbit/inspection cameras, Thermal Vision with a component inspector (explain, energy flow, history, math), X-Ray control volumes, checkpoints, catapult launch from the Lab's tank, flight coach, pause menu |
| Flight Debrief | Authoritative Python replay of every flight: summary (what went well, what limited you), change one decision, 3D replay with Thermal Vision, temperatures, energy; in Engineering mode also flight data, events, browser-vs-Python agreement and CSV export |
| Campaign | 7 missions with engineering scores (M1 First Flight, M2 Under Pressure, M3 ADT Payload, M4 Air Race, M5 Desert Heat + Cooling Failure, M6 Endurance, M7 Emergency Glide) and achievements |
| Interactive Lessons | 14 lessons: predict → experiment with the real model → observe → understand → challenge |
| Comparison & What-If | One-variable what-if on the Category 6 rig; overlay saved lab cases and aircraft builds |
| Wind Tunnel | Power required vs available, L/D, best endurance and range speeds, propeller test stand |
| Investigations | 8 parameter studies (5 Category 6, 3 aircraft) with observations computed from the results |
| Engineering Validation | Runs the full validation suite live (51 checks) |
| Course Reference | Course method, worked examples reproduced by the engine (X4, Ex. 5, sample 15), glossary |
| Professor Demo Mode | Ten preconfigured, live-computed scenes in about five minutes, with a presenter clock |

## Memory safety
An earlier development build let one Python process grow until the computer froze (see
`docs/INCIDENT_MEMORY.md`). Memory is now bounded by design: every tank-fill solve has hard work limits (2 × 10⁶
right-hand-side evaluations, 50 segments) and stops with a message instead of running on; heavy results live in
fixed-size caches; the flight recorder keeps the 25 most recent flights with compact input logs; saved lab cases are
capped at 50. In a six-round browser soak test (fly, end, debrief, lab change, demo) the server levelled at about
210 MB.

## Project structure
```
app.py                 entry point and navigation
engine/                thermodynamic and flight models (pure Python, unit tested), validation suite
game/                  component catalog, missions and scoring, session state
viz/                   theme, plots, Show-Me-the-Math panels
components/            browser components (no build step): flight/ (Three.js), lab/ (SVG P&ID), builder/ (3D drag-and-drop),
                       menu3d/ (main-menu scene), shared/ (aircraft model), hangar/ (earlier 2D builder, kept, unused)
screens/               Streamlit pages
investigations/        parameter studies, mission verification, run_all.py (figures and CSV)
tests/                 pytest suite
docs/                  THERMODYNAMIC_MODEL.md, VALIDATION.md, REQUIREMENTS_CHECKLIST.md, PROGRESS.md, PHASE2_PROGRESS.md,
                       INCIDENT_MEMORY.md, DEPLOY.md, PROJECT_PLAN.md
static/vendor/         three.module.min.js (r170, MIT licence) served by Streamlit static serving
```

## Tests and reproducibility
```bash
pip install -r requirements-dev.txt
PYTHONPATH=. pytest -q                              # 287 tests
PYTHONPATH=. python investigations/run_all.py       # regenerates every investigation table and figure
PYTHONPATH=. python scripts/make_validation_md.py   # regenerates docs/VALIDATION.md from a live run
```

## Model summary
See `docs/THERMODYNAMIC_MODEL.md`. Course sign convention: Q > 0 into the system, W > 0 out of the system. Air is an
ideal gas with constant specific heats from Table A.5. Items outside AME 310 (entropy, isentropic efficiency, exergy,
aerodynamics) are labelled "Beyond AME 310" in the app.

## Deliverables
| File | Regenerate with |
|---|---|
| `report/AEROTHERM_Report.docx`: technical report, MLA format | `PYTHONPATH=. python scripts/make_report.py` |
| `presentation/AEROTHERM.pptx`: 14-slide presentation | `PYTHONPATH=. python scripts/make_presentation.py` |
| `submission/AEROTHERM_source_code.pdf`: all source code with line numbers | `python scripts/make_code_pdf.py` |
| `submission/screenshots/`: 23 interface screenshots | `python scripts/screenshots.py` (needs the app running on 127.0.0.1:8599 and Chrome) |
| `investigations/results/`: tables, figures, observations, mission verification | `PYTHONPATH=. python investigations/run_all.py` |
| `docs/REQUIREMENTS_CHECKLIST.md`: every assignment requirement mapped to where it is met | |

The report and presentation compute every number at build time from the engine and the results folder.

## Credits and licences
* Three.js r170 © 2010–2024 three.js authors, MIT licence (`static/vendor/THREE_LICENSE.txt`).
* Thermodynamic notation and worked-example values: Borgnakke, C. and Sonntag, R. E., *Fundamentals of
  Thermodynamics*, and AME 310 course materials (used for verification only; the course materials are **not** included
  in this repository).
* ISA reference values: *U.S. Standard Atmosphere, 1976*.
