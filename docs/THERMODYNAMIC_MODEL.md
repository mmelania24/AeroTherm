# AEROTHERM — Thermodynamic and Flight Model

This document lists every equation, assumption and numerical method used by the engine (`engine/`).
Notation and sign convention follow the AME 310 course text (Borgnakke & Sonntag, *Fundamentals of Thermodynamics*):
states 1, 2, 3; inlet *i*, exit *e*; **Q > 0 into the system, W > 0 out of the system**.
Items marked **[Beyond AME 310]** use material outside the course (entropy, isentropic efficiency, exergy, aerodynamics)
and are labelled the same way in the app.

## 0. Units and properties
* All engine calculations use SI base units: Pa, K, J, W, kg, m, s. kPa, kJ and °C appear only in the interface.
* Air is an ideal gas with constant specific heats (Table A.5): R = 287 J/kg·K, c_p = 1004 J/kg·K, c_v = 717 J/kg·K,
  k = c_p/c_v = 1.40028. (The rounded k = 1.400 printed in the table differs by 0.02 %; validation shows its effect.)
* h = c_p T, u = c_v T (reference 0 K), Pv = RT.
* **[Beyond AME 310]** s − s₀ = c_p ln(T/T₀) − R ln(P/P₀); non-flow exergy per unit mass
  φ = (u − u₀) + P₀(v − v₀) − T₀(s − s₀); flow exergy ψ = (h − h₀) − T₀(s − s₀) + V²/2. Dead state T₀ = 298.15 K, P₀ = 101.325 kPa.

## 1. Category 6 system: compressor → aftercooler → storage tank → pneumatic catapult

### 1.1 Compressor (SSSF control volume) — `engine/compressor.py`
Assumptions: steady state, steady flow (SSSF); adiabatic; ΔKE ≈ ΔPE ≈ 0; ideal gas, constant c_p.
* Mass: ṁ_i = ṁ_e = ṁ.
* Energy: 0 = −Ẇ + ṁ(h₁ − h₂) ⇒ **Ẇ = ṁ c_p (T₁ − T₂) < 0** (work input).
* Exit temperature, three selectable models:
  * prescribed T₂ (course-style problems such as X4);
  * **[Beyond AME 310]** isentropic efficiency: T₂s = T₁ r^((k−1)/k), T₂ = T₁ + (T₂s − T₁)/η_s;
  * polytropic: T₂ = T₁ r^((n−1)/n).
* **Discharge-pressure assumption.** The compressor discharges into the tank through a short line, so
  P₂ = P_tank + ΔP_line (ΔP_line is a user parameter, default 0). Because the line volume is negligible compared with
  the tank, the compressor CV is quasi-steady: its residence time (milliseconds) is much shorter than the tank fill
  time (tens of seconds), so at each instant it is solved as an SSSF device with the current tank pressure.
* **Invalid ratios.** If P₂ < P₁ (r < 1) the check valve leads flow straight through; r is clamped to 1 (no compression,
  Ẇ = 0) and a warning is issued. η_s ∉ (0, 1] or non-positive pressures, temperatures or mass flows raise errors.
* Mass flow: prescribed (positive-displacement) ṁ_rated × η_v with the clearance model η_v = 1 + c − c r^(1/n)
  (c = 0 gives an ideal positive-displacement pump).
* Electrical input: Ẇ_elec = −Ẇ / η_motor.

### 1.2 Aftercooler (SSSF heat exchanger) — `engine/heat_exchanger.py`
Assumptions: SSSF; no work; negligible pressure drop; ΔKE ≈ ΔPE ≈ 0.
* Effectiveness model: T₃ = T₂ − ε (T₂ − T_coolant), with T_coolant = T_amb.
* Energy: **Q̇ = ṁ c_p (T₃ − T₂) ≤ 0** (heat leaves the air). Cooling-water flow for course problems: ṁ_w = −Q̇/(c_w ΔT_w).

### 1.3 Storage tank (transient, uniform-state control volume) — `engine/tank_system.py`
Assumptions: rigid (W = 0); uniform state; ideal gas; inlet at T₃; outlet (vent) at the tank state; wall heat transfer
Q̇ = −hA (T − T_amb) + Q̇_ext.
* Mass: dm/dt = ṁ_i − ṁ_e.
* Energy (rate form of the USUF equation): d(m c_v T)/dt = Q̇ + ṁ_i c_p T₃ − ṁ_e c_p T, which gives
  **m c_v dT/dt = Q̇ + ṁ_i (c_p T₃ − c_v T) − ṁ_e R T**.
* State: P = mRT/V.
* The integrated form over a fill is the course USUF equation m₂u₂ − m₁u₁ = ₁Q₂ − ₁W₂ + Σm_i h_i − Σm_e h_e.
  The post-processor evaluates each term by trapezoidal integration of the saved fluxes and reports the residual.
* Compressor cut-off by a pressure switch (event location), optional vent through an orifice, relief limit.
* Validity limits: the run stops with a warning if the gas temperature falls to 100 K (an external cooler removing more
  energy than the gas holds; air liquefies near 80 K). A warning is shown above 1000 K, where constant specific heats
  are no longer accurate.

### 1.4 Valves: throttling versus nozzle/orifice discharge — `engine/valves.py`
Two different control volumes are used and kept distinct.
* **Throttling valve** (SSSF, adiabatic, no work, ΔKE ≈ 0): h_e = h_i ⇒ T_e = T_i for an ideal gas;
  **[Beyond AME 310]** s_gen = −R ln(P_e/P_i) > 0.
* **Nozzle/orifice** (SSSF, adiabatic, no work, KE retained): h_i = h_e + V_e²/2 with isentropic expansion to the throat.
  The flow is choked when P_down/P_up ≤ (2/(k+1))^(k/(k−1)) = 0.528. The mass flow uses an effective area C_dA.
  **Regularisation:** near equal pressures the subsonic law behaves like ṁ ≈ C_dA √(2ρΔP), whose slope is infinite at
  ΔP = 0. Inside the band 1 − P_low/P_high < 10⁻³ the flow is therefore taken linear in ΔP, continuous with the exact law
  at the band edge. This changes the flow only while the two pressures are within 0.1 % of each other; the baseline
  launch is unchanged to ≥ 4 significant figures. Without it the solvers stall when two volumes equalise
  (see INCIDENT_MEMORY.md).
  This model is used for the launch valve and the tank vent.

### 1.5 Pneumatic catapult (closed gas system + moving boundary) — `engine/launcher.py`
Tank (adiabatic during the 0.1–0.3 s stroke) → launch valve (orifice) → launch cylinder (open system with a moving
boundary, the course's "transient piston-cylinder fed by a line") → piston, shuttle and aircraft (Newton's second law).
Six states: m_t, T_t, m_c, T_c, x, v.
* d(m_t c_v T_t)/dt = −ṁ c_p T_t; d(m_c c_v T_c)/dt = ṁ c_p T_t − P_c A v; M dv/dt = (P_c − P_amb)A − F_fric − M g sin θ.
* Energy check (the gas in tank + cylinder is a control mass with Q = 0): ΔU_gas = −W_b, with W_b = ∫P_c A v dt.
  The piston energy check is W_b = P_amb ΔV + ΔKE + friction work + ΔPE.
* **Shuttle stop.** If the shuttle comes to rest before the end of the stroke (friction and incline exceed the gas
  force), the launch is reported as failed, with the distance travelled. A restart is not modelled.
* **Stored energy is not launch energy.** The app reports U, the non-flow exergy Φ (the maximum useful work), the
  boundary work and the actual kinetic energy. Validation checks W_useful ≤ Φ_initial − Φ_final (second law).

## 2. Electric aircraft

### 2.1 Atmosphere — `engine/atmosphere.py`
ISA troposphere with a temperature offset: T = T₀ − L h + ΔT, P = P₀ (1 − L h/T₀)^(g/(R L)), ρ = P/(RT), valid
−500 to 11 000 m.

### 2.2 Battery, ESC, motor (each its own CV) — `engine/electric.py`
* Pack N_s × N_p: R_pack = N_s R_cell / N_p, V_oc = N_s · OCV(SOC) with a linear OCV from 3.5 V to 4.2 V per cell.
* For a terminal power demand P_t, the current solves V_oc I − I² R_pack = P_t (smaller root). If V_oc² < 4 R_pack P_t
  the pack is power-limited: I = V_oc/(2 R_pack).
* Balances (exact to round-off): P_chem = V_oc I = P_t + I² R_pack; Q̇_ESC = (1 − η_ESC) P_t; Q̇_motor = (1 − η_m) P_in;
  P_shaft = η_m η_ESC P_t. SOC: dSOC/dt = −I/(3600 N_p C).

### 2.3 Propeller (SSSF CV with kinetic energy) — `engine/propeller.py`
Ideal actuator disk: inlet far upstream at V∞, exit in the slipstream at V_e = V∞ + 2v_i, adiabatic, Δh ≈ 0, ΔPE ≈ 0.
* −Ẇ_shaft,ideal = ṁ (V_e² − V∞²)/2, T = ṁ (V_e − V∞), ṁ = ρ A (V∞ + v_i) ⇒ P_ideal = T (V∞ + v_i).
* A profile factor η_prof accounts for blade drag: η_prof P_shaft = T(V∞ + v_i), solved by a fixed 12-step Newton
  iteration that is identical in Python and JavaScript. Static limit: T₀ = (2ρA P²)^(1/3).
* The shaft work that does not become thrust work is reported as slipstream kinetic energy plus profile losses.

### 2.4 Lumped thermal models (battery, ESC, motor)
m c dT/dt = Q̇_gen − hA_eff (T − T_amb), with hA_eff = hA₀ + hA₁ · CF · (V_cool/10 m/s)^0.8.
Here V_cool is the internal cooling-air speed (cooling-design fraction × airspeed) or the slipstream speed for the
motor, and CF is the cooling factor (reduced in the cooling-failure mission). This has the same ODE form as the
course's well-stirred tank example, T(t) = T∞ + (T₀ − T∞) e^(−t/τ) with τ = mc/hA. ESC thermal protection limits
power to 50 % above the limit, with 10 K hysteresis.

### 2.5 Aerodynamics and flight dynamics [Beyond AME 310] — `engine/flight.py`
* C_L = C_L0 + C_Lα α up to the stall angle, then a post-stall drop. Parabolic polar C_D = C_D0 + C_L²/(π e AR) plus
  gear, flap and stall increments. Side force from sideslip.
* Point-mass translational dynamics with rate-commanded attitude: the elevator commands angle of attack, the ailerons a
  roll rate (with optional auto-level), the rudder a yaw rate plus weathervane stability. Control power scales with
  (V/V_ctrl)². This is an educational flight model, not a 6-DOF rigid-body model.
* Semi-implicit Euler at a fixed 1/120 s step. The browser (JavaScript) and Python implementations are line-by-line
  mirrors. The browser logs control inputs and Python replays them authoritatively.
* Ground contact: wheels or skid, rolling and braking friction, nose-wheel steering, and touchdown checks (sink rate
  > 3 m/s, bank > 20°, nose-down, gear up, water).
* First-law ledger of the aircraft: chemical energy, the heat of each component, shaft work, thrust work, propeller
  losses, and the work of drag, gravity, lift/side force and friction.

## 3. Numerical methods
* Category 6 fill: `scipy.integrate.solve_ivp` (DOP853 by default, Radau for stiff limits), rtol 1e-10. The run is
  split into segments at breakpoints (cut-off event, vent opening) so that discontinuities are never integrated across.
* Independent fixed-step RK4 implementation for the convergence study (observed order ≈ 4).
* Catapult: LSODA with an end-of-stroke event.
* Every ODE solve has a hard work budget (`engine/solver_guard.py`). Past it, the run stops with a clear message,
  so time and memory are always bounded. Normal runs use under 4 % of the budget.
* Post-processing: cumulative trapezoid integrals of every flux give the USUF balance terms independently of the ODE
  state. Absolute and relative residuals are reported.

## 4. Course alignment
| Course topic | Where it appears |
|---|---|
| SSSF energy equation, compressor and heat exchanger | Lab: compressor, aftercooler; course problem X4 reproduced exactly |
| USUF/transient tank filling, kT_i, cheat-sheet T₂ and m_i formulas | Lab tank; Learn module 3; Validation |
| Well-stirred tank / lumped transient (Ex. 5) | Aircraft component temperatures; Learn module 4 |
| Final sample 15 (variable inlet T, heat loss, cooling) | `engine/tank_generic.py`; Validation |
| Boundary work, polytropic process | Catapult cylinder; polytropic launch check |
| Throttling versus nozzle | Valves module; catapult valve |
| Six-step solution method | Every "Show Me the Math" panel |

## 5. Main limitations
Constant specific heats; lumped (uniform) temperatures; representative component data (not measurements of specific
products); quasi-steady compressor; idealized propeller (momentum theory with a constant profile factor); educational
flight dynamics. No experimental validation against hardware was performed. All validation is analytical, course
problems, reference data, conservation, or numerical (see VALIDATION.md).
