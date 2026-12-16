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
Open http://localhost:8501. Python 3.11+ is required (developed on Python 3.15 with Streamlit 1.68).

## What is inside
| Screen | What it does |
|---|---|
| Hangar | Drag-and-drop assembly (SVG side view with snap slots), live mass/CG/T-W/stall speed, pre-flight checklist, thermal preview, worked solutions, Learn cards |
| Thermo Lab | Category 6 rig: animated P&ID with Thermal Vision, 8 graph sets, USUF energy and mass balance with residuals, steady vs transient, Show Me the Math, Mission 2, catapult launch |
| Fly | Three.js 3D flight simulator: keyboard, throttle lever and joystick, 11 instruments, chase/cockpit/orbit/inspection cameras, Thermal Vision (T), X-Ray control volumes (X), checkpoints, catapult (SPACE) |
| Missions | 7 missions with engineering scores (M1 First Flight, M2 Under Pressure, M3 ADT Payload, M4 Air Race, M5 Desert Heat + Cooling Failure, M6 Endurance, M7 Emergency Glide) |
| Recorder | Authoritative Python replay of every flight: 3D replay with Thermal Vision, data plots, first-law energy ledger, browser-vs-Python agreement, CSV export |
| Compare / What-If | One-variable what-if on the Category 6 rig; overlay saved lab cases and aircraft builds |
| Wind Tunnel | Power required vs available, L/D, best endurance and range speeds, propeller test stand |
| Investigations | 8 parameter studies (5 Category 6, 3 aircraft) with observations computed from the results |
| Learn | Course method, worked examples reproduced by the engine (X4, Ex. 5, sample 15), predict-then-test, glossary |
| Validation | Runs the full validation suite live |
| Demo | Guided five-minute tour |

## Project structure
```
app.py                 entry point and navigation
engine/                thermodynamic and flight models (pure Python, unit tested), validation suite
game/                  component catalog, missions and scoring, session state
viz/                   theme, plots, Show-Me-the-Math panels
components/            browser components (no build step): flight/ (Three.js), lab/ (SVG P&ID), hangar/ (drag-and-drop)
screens/               Streamlit pages
investigations/        parameter studies, mission verification, run_all.py (figures and CSV)
tests/                 pytest suite
docs/                  THERMODYNAMIC_MODEL.md, VALIDATION.md, REQUIREMENTS_CHECKLIST.md, PROGRESS.md, DEPLOY.md, PROJECT_PLAN.md
static/vendor/         three.module.min.js (r170, MIT licence) served by Streamlit static serving
```

## Tests and reproducibility
```bash
pip install -r requirements-dev.txt
PYTHONPATH=. pytest -q                              # 105 tests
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
| `presentation/AEROTHERM.pptx`: 13-slide presentation | `PYTHONPATH=. python scripts/make_presentation.py` |
| `submission/AEROTHERM_source_code.pdf`: all source code with line numbers | `python scripts/make_code_pdf.py` |
| `submission/screenshots/`: interface screenshots | `python scripts/screenshots.py` (needs the app running on port 8599 and Chrome) |
| `investigations/results/`: tables, figures, observations, mission verification | `PYTHONPATH=. python investigations/run_all.py` |
| `docs/REQUIREMENTS_CHECKLIST.md`: every assignment requirement mapped to where it is met | |

The report and presentation compute every number at build time from the engine and the results folder.

## Credits and licences
* Three.js r170 © 2010–2024 three.js authors, MIT licence (`static/vendor/THREE_LICENSE.txt`).
* Thermodynamic notation and worked-example values: Borgnakke, C. and Sonntag, R. E., *Fundamentals of
  Thermodynamics*, and AME 310 course materials (used for verification only; the course materials are **not** included
  in this repository).
* ISA reference values: *U.S. Standard Atmosphere, 1976*.
