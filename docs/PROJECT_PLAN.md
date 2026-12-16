# AEROTHERM: Project Plan (approved rev. 2)

> This is the plan approved before implementation, kept as written. Two later changes:
> - The course materials were added after approval. The model was then aligned with Borgnakke & Sonntag notation and
>   the course sign convention (W > 0 out of the system; Table A.5 properties) in place of Çengel & Boles. See
>   `THERMODYNAMIC_MODEL.md`.
> - The Streamlit pages live in `screens/`, not `pages/`. A `pages/` folder triggers Streamlit's legacy automatic
>   multipage mode, which bypasses `app.py`.
>
> Status against this plan is tracked in `PROGRESS.md` and `REQUIREMENTS_CHECKLIST.md`.

## Context
AME 310 Category 6 resubmission (individual; Prof. Penkova approved the RC-aircraft concept). **Due Thu Dec 17 2026.**
- Sources available: the assignment PDF, two emails, and the brainstorm note. No course slides yet; notation follows Çengel & Boles conventions, documented in THERMODYNAMIC_MODEL.md, and nothing course-specific is invented.
- Environment: Python 3.15.2, Streamlit 1.68, NumPy, SciPy, Plotly, git, Chrome. No Node, so components are built-free (vanilla JS plus vendored Three.js).
- Core loop (user requirement): **Build → test → operate pneumatic launch system → preflight → fly → missions → debrief → improve design.** One shared aircraft configuration drives the flight model, thermal model, and missions.

## Essential features (none deferred)
- Validated Category 6 model (compressor → aftercooler → tank → launch)
- Drag-and-drop SVG/2.5D hangar with snap slots
- Controllable 3D flight: takeoff, turn, climb, descend, land; keyboard plus throttle lever and joystick; instruments; chase and cockpit cameras; checkpoints
- Thermal Vision in the Lab, the Flight sim, and Replay
- Show Me the Math built alongside each component
- Component Learn cards
- Missions (7), Free Play, Comparison/What-If
- ≥5 Category 6 investigations plus aircraft investigations
- Quantitative validation
- Flight recorder and debrief
- All deliverables

Deferred until the essentials work (not removed):
- Extra aircraft types (piston, turboprop, jet)
- Missions 5, 6, 11, 12
- Optional cycle labs (Brayton, Rankine, refrigeration)
- Extensive environments
- Wind-tunnel airflow animation
- Large standalone Learn library

## Engineering model (SI base units everywhere: Pa, K, J, W, kg, s; kPa/kJ appear only in display)
**Compressor (SSSF, adiabatic, ideal gas, constant cp):**
- Prescribed mass flow (positive-displacement model).
- Discharge pressure P₂ = P_tank + ΔP_line. ΔP_line is a documented user parameter (default 0 with a negligible-drop justification, and a sensitivity shown).
- T₂s = T₁ r^((k−1)/k); T₂ = T₁ + (T₂s − T₁)/η_c; Ẇ = ṁ cp (T₂ − T₁); ṡ_gen ≥ 0.
- Guards:
  - r < 1 → check-valve/no-compression handling with a warning.
  - η ∉ (0, 1] → error.
  - A relief valve stops filling at P_max.

**Aftercooler (SSSF HX):** T₃ = T₂ − ε(T₂ − T_amb), with Q̇ and S_gen computed.

**Tank (rigid uniform-state CV):**
- dm/dt = ṁ_in − ṁ_out
- d(m cv T)/dt = ṁ_in cp T₃ − ṁ_out cp T + Q̇_wall, with Q̇_wall = −hA(T − T_amb)

**Valves (distinct CVs):**
- (a) Regulator/throttle: isenthalpic h_in = h_out, ΔKE neglected downstream, S_gen > 0.
- (b) Discharge orifice: isentropic nozzle to the throat (KE retained), with choked/unchoked flow and a C_d factor. The report states each CV and its assumptions.

**Stored energy vs available work:**
- Report U, the non-flow exergy Φ = (u − u₀) + P₀(v − v₀) − T₀(s − s₀) per kg × m, and the flow exergy ψ for the streams, and keep the two clearly separated.
- **Launch model:** after the tank closes, the gas expands from the tank into a launch cylinder pushing a shuttle. This is a closed system, adiabatic, polytropic n (default k).
  - W_b = (P₁V₁ − P₂V₂)/(n − 1).
  - Useful = η_mech (W_b − P₀ΔV_cyl).
  - KE = ½ m_ac V² gives the launch speed.
- Validation checks W_useful ≤ ΔΦ (second law). The model is documented as a simplified catapult connecting the Category 6 rig to the flight sim.

**Electric drivetrain:**
- Pack Ns × Np: R_pack = Ns R_cell / Np; V_oc = Ns OCV(SOC); I_pack from the power demand (quadratic solve).
- Q̇_batt = I² R_pack.
- Checks: V_oc I = V_term I + I² R. ESC and motor losses are P_in(1 − η). The ESC → motor → shaft power chain balances to round-off.
- Lumped thermal for each component: m c dT/dt = Q̇_gen − hA(V)(T − T_amb), with limits.

**Propeller (actuator disk CV):**
- Ẇ_shaft,ideal = ṁ(V_e² − V∞²)/2 (KE is the dominant term; Δh negligible).
- T = ṁ(V_e − V∞); ṁ = ρ A V_disk; FM/η_p loss factor.
- Static and forward-flight closed-form checks.

**Atmosphere:** ISA troposphere with ΔT_ISA (hot/cold day).

**Aerodynamics:** CL(α) with a stall break, a drag polar, and a point-mass flight model with attitude kinematics and ground roll/brakes. It is documented as an educational model, not 6-DOF.

**Numerics:**
- solve_ivp (LSODA, tight tolerances) plus an independent fixed-step RK4.
- **Independent validation:**
  - Analytical solutions: adiabatic fill; fill with hA and constant inlet; empty-tank kT_in limit; isothermal limit; adiabatic blowdown; lumped exponential.
  - Post-processing balances by trapezoidal integration of saved fluxes (not the ODE's own cumulative states).
  - dt-halving observed order, solver-vs-solver agreement, limiting cases, and invalid-input tests.
  - Absolute plus relative tolerances, with the rationale documented.
  - JS flight mirror vs Python replay.

## Architecture
- `engine/` (pure Python, tested) → `game/` (catalog, missions, scoring, state) → `viz/` (plots, math panels, CSS) → `components/` (built-free bidirectional Streamlit components: hangar, lab animator, flight sim) → `screens/` + `app.py`.
- **The flight sim runs a JS mirror at 60 Hz** with parameters from Python. The log returns to Python, and Python replays it authoritatively for the debrief and validation.
- **Feasibility spike first:** a controllable plane in Three.js plus a data round-trip.

## Missions (one mission engine, one flight world)
1. M1 First Flight
2. M2 Under Pressure (Lab)
3. M3 ADT Payload Challenge
4. M4 Air Race
5. M7/9 Desert Heat + Cooling Failure
6. M8 Endurance
7. M10 Emergency Glide

Each has objectives, success criteria, an engineering score formula, and a post-mission explanation. Thresholds come from real simulation runs, and achievability is tested by scripted runs.

## Investigations
Category 6:
1. Pressure ratio
2. η_c
3. hA
4. ṁ and initial state
5. **Aftercooler ε**, reported for both fixed duration and fixed target pressure

Aircraft:
6. Payload
7. Ambient temperature + cooling
8. Throttle strategy

## Order of work
0. Scaffold, docs skeleton, **flight + component feasibility spike**
1. Engine: Category 6, tests, THERMODYNAMIC_MODEL/VALIDATION docs as they are written
2. Lab page: animated P&ID with Thermal Vision, plots, Show Me the Math, Learn cards, M2, Free Play, Comparison, Inv 1–5, Validation page
3. Aircraft engine and tests; drag-and-drop hangar; preflight
4. Full flight sim: instruments, lever, joystick, cameras, Thermal Vision, X-Ray, checkpoints, catapult launch; recorder/debrief; missions
5. Inv 6–8; Demo mode; polish
6. MLA report (.docx), PPT, code PDF, screenshots, README, deploy guide, final checklist

GitHub and Streamlit deploy happen only with explicit permission.

## Verification
- `pytest`
- `streamlit.testing.v1.AppTest` per page
- Headless Chrome screenshots
- `investigations/run_all.py`
- A fresh-venv install of requirements.txt
