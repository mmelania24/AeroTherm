# AEROTHERM — Validation Report

*Generated automatically by `scripts/make_validation_md.py` from a live run of `engine.validation.run_all()` (51/51 checks passed, 2.6 s).*

## Tolerance policy

ENGINEERING VALIDATION SUITE.

Every check returns a row:
    name, category, relation (governing relationship), expected, calculated, abs_err, rel_err,
    tol (and tol_type), passed, explanation, kind
kind distinguishes:
    "verification-analytic"  : numerical model vs an independently derived closed-form solution
    "verification-course"    : numerical model vs a worked AME 310 problem (professor's solution values)
    "verification-reference" : vs published reference data (U.S. Standard Atmosphere 1976)
    "conservation"           : post-processed mass / energy balance residuals
    "numerical"              : solver convergence and solver-setting independence
    "physical-consistency"   : second-law and limit checks
None of these is EXPERIMENTAL validation (comparison with measured hardware data); that distinction is
stated on the Validation page and in the report.

TOLERANCE POLICY (explained on the Validation page):
  * analytic comparisons of the ODE solution: rel 1e-6 (solver rtol is 1e-10; the remainder is
    output interpolation and the rounded Table A.5 constants)
  * post-processed balances: rel 1e-4 — the trapezoid rule on ~1200 samples has O(dt^2) error;
    a separate check shows the residual falls ~4x when the sampling is doubled (quadrature, not model error)
  * course worked problems: rel 0.5 % — the professor's solutions round intermediate values to 3-4 digits
  * ISA table: rel 0.1 % — table values are printed to 4-5 significant figures

## Results by category

### Category 6 — SSSF devices

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Course X4: compressor power | -100400 W | -100400 | 0.005 (rel) | ✅ | verification-course |
| Course X4: aftercooler heat | -95400 W | -95380 | 0.005 (rel) | ✅ | verification-course |
| Course X4: cooling-water flow | 2.28 kg/s | 2.28182 | 0.005 (rel) | ✅ | verification-course |
| Ideal compressor exit temperature | 543.595 K | 543.595 | 1e-12 (rel) | ✅ | verification-analytic |
| Actual compressor work = ideal / eta_s | -305712 J/kg | -305712 | 1e-12 (rel) | ✅ | verification-analytic |

### Category 6 — second law (extension)

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Isentropic compression generates no entropy | 0 W/K | 0 | 1e-09 (abs) | ✅ | physical-consistency |
| Actual compression generates entropy | 0 W/K | 106.612 | 0 (rel) | ✅ | physical-consistency |
| Entropy generated in the tank >= 0 | 0 J/K | 2.79973 | 0 (rel) | ✅ | physical-consistency |
| Stored exergy cannot exceed electrical work | 7305.57 J | 3434.61 | 0 (rel) | ✅ | physical-consistency |

### Category 6 — transient tank

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Insulated fill T(t) vs closed form | 0  | 9.79795e-16 | 1e-06 (abs) | ✅ | verification-analytic |
| Insulated fill: AME 310 cheat-sheet formula | 406.774  | 406.774 | 1e-06 (rel) | ✅ | verification-course |
| Insulated fill: admitted mass formula | 0.06 kg | 0.06 | 1e-06 (rel) | ✅ | verification-course |
| Fill with wall heat loss vs closed form | 0  | 1.77287e-15 | 1e-06 (abs) | ✅ | verification-analytic |
| Evacuated-tank limit T2 -> k T_i | 417.487 K | 417.487 | 1e-06 (rel) | ✅ | verification-analytic |
| Isothermal limit (hA -> infinity) | 298.15 K | 298.159 | 0.001 (rel) | ✅ | verification-analytic |
| Sealed-tank cooling vs exponential | 0  | 8.24095e-16 | 1e-06 (abs) | ✅ | verification-analytic |
| Sealed tank: P3 = P2 T3/T2 | 511148 Pa | 511148 | 1e-09 (rel) | ✅ | verification-course |
| Course sample 15: final temperature | 550 K | 550.015 | 0.005 (rel) | ✅ | verification-course |
| Course sample 15: final pressure | 600000 Pa | 600016 | 0.005 (rel) | ✅ | verification-course |

### Category 6 — transient tank (depletion)

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Adiabatic choked blowdown vs closed form | 0  | 2.23105e-15 | 1e-06 (abs) | ✅ | verification-analytic |

### Category 6 — conservation

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Tank mass conservation (post-processed) | 0  | 4.11058e-06 | 0.0001 (abs) | ✅ | conservation |
| Tank energy conservation (post-processed) | 0  | 4.68102e-06 | 0.0001 (abs) | ✅ | conservation |
| Whole-system energy (compressor + aftercooler + tank) | 0  | 4.68102e-06 | 0.0001 (abs) | ✅ | conservation |
| Energy residual is quadrature error (O(dt^2)) | 4  | 3.99919 | 0.15 (rel) | ✅ | numerical |

### Numerical methods

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| RK4 time-step convergence order | 4  | 4.09987 | 0.1 (rel) | ✅ | numerical |
| RK4 (dt = 0.05 s) vs DOP853 final pressure | 1.03222e+06 Pa | 1.03222e+06 | 1e-08 (rel) | ✅ | numerical |
| Solver tolerance independence | 1.03222e+06 Pa | 1.03222e+06 | 1e-05 (rel) | ✅ | numerical |

### Pneumatic catapult

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Launcher: control-mass energy balance | 0  | 9.80788e-07 | 0.0001 (abs) | ✅ | conservation |
| Launcher: piston work-energy balance | 0  | 8.41854e-07 | 0.0001 (abs) | ✅ | conservation |
| Launcher reversible limit = polytropic work (n = k) | 1261.13 J | 1255.22 | 0.01 (rel) | ✅ | verification-analytic |
| Launcher: valve losses vanish as the valve opens | 0  | 1 | 0 (rel) | ✅ | numerical |

### Pneumatic catapult (extension)

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Launcher: useful work <= exergy decrease | 1051.05 J | 836.73 | 0 (rel) | ✅ | physical-consistency |
| Launcher: entropy generated >= 0 | 0 J/K | 0.718844 | 0 (rel) | ✅ | physical-consistency |

### Aircraft — atmosphere

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| ISA at 1000 m: pressure | 89876 Pa | 89872.6 | 0.001 (rel) | ✅ | verification-reference |
| ISA at 1000 m: density | 1.1117 kg/m^3 | 1.11182 | 0.0015 (rel) | ✅ | verification-reference |
| ISA at 2000 m: pressure | 79501 Pa | 79491.6 | 0.001 (rel) | ✅ | verification-reference |
| ISA at 2000 m: density | 1.0066 kg/m^3 | 1.00663 | 0.0015 (rel) | ✅ | verification-reference |
| ISA at 3000 m: pressure | 70121 Pa | 70103.8 | 0.001 (rel) | ✅ | verification-reference |
| ISA at 3000 m: density | 0.90925 kg/m^3 | 0.909228 | 0.0015 (rel) | ✅ | verification-reference |

### Aircraft — electrical

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Battery: pack heat = sum of cell heats | 12.133 W | 12.133 | 1e-12 (rel) | ✅ | verification-analytic |
| Battery: chemical power = terminal power + Joule heat | 507.489 W | 507.489 | 1e-12 (rel) | ✅ | conservation |
| Drivetrain energy balance | 507.489 W | 507.489 | 1e-12 (rel) | ✅ | conservation |

### Aircraft — propeller

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Propeller static thrust (momentum theory) | 22.9387 N | 22.9387 | 1e-09 (rel) | ✅ | verification-analytic |
| Propeller CV energy: shaft work -> slipstream KE | 240 W | 240 | 1e-08 (rel) | ✅ | conservation |
| Propeller CV momentum | 13.0523 N | 13.0523 | 1e-08 (rel) | ✅ | conservation |

### Aircraft — lumped thermal model

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Course well-stirred tank T at 10 min | 30.9 °C | 30.8822 | 0.005 (rel) | ✅ | verification-course |
| Course well-stirred tank T at 20 min | 25.7 °C | 25.6908 | 0.005 (rel) | ✅ | verification-course |
| Course well-stirred tank T at 30 min | 23.8 °C | 23.7817 | 0.005 (rel) | ✅ | verification-course |
| Course well-stirred tank T at 60 min | 22.7 °C | 22.7267 | 0.005 (rel) | ✅ | verification-course |

### Aircraft — flight model

| Check | Expected | Calculated | Tolerance | Pass | Kind |
|---|---|---|---|---|---|
| Flight model time-step convergence (first order) | 2  | 1.99502 | 0.35 (rel) | ✅ | numerical |
| Flight energy ledger closes | 5492.19 J | 5492.19 | 1e-09 (rel) | ✅ | conservation |

### Explanations

- **Course X4: compressor power** — AME 310 practice problem X4 (compressor + aftercooler). Negative sign = work IN, matching the course convention.
- **Course X4: aftercooler heat** — Heat removed from the air (negative, out of the CV).
- **Course X4: cooling-water flow** — Water absorbs the heat the air loses (big-CV check).
- **Ideal compressor exit temperature** — eta_s = 1 limit vs a hand calculation with k = Cp/Cv = 1.40028. The rounded k = 1.400 printed in Table A.5 would give 543.43 K (0.03 % lower) — a table-rounding effect, not a model error.
- **Actual compressor work = ideal / eta_s** — Definition of isentropic efficiency (extension beyond AME 310).
- **Isentropic compression generates no entropy** — Reversible adiabatic compression: s_gen = 0.
- **Actual compression generates entropy** — Irreversible compression must have s_gen > 0.
- **Insulated fill T(t) vs closed form** — Max relative error over the whole fill (expected 0). Derived by separating variables in m c_v dT/dt = m_dot (c_p T_i - c_v T).
- **Insulated fill: AME 310 cheat-sheet formula** — Final temperature vs the course's derived USUF result (same P2).
- **Insulated fill: admitted mass formula** — Cheat sheet J: mass to fill as a function of P.
- **Fill with wall heat loss vs closed form** — A = m_dot c_v + hA, B = m_dot c_p T_i + hA T_amb (derivation on this page).
- **Evacuated-tank limit T2 -> k T_i** — Course derivation; k T_i = 417.5 K (tank starts at 50 Pa, so the residual initial gas shifts the value slightly).
- **Isothermal limit (hA -> infinity)** — A very conductive wall keeps the gas at ambient temperature.
- **Sealed-tank cooling vs exponential** — After the compressor stops the tank is a control mass (tau = 14.3 s).
- **Sealed tank: P3 = P2 T3/T2** — Constant m and V: pressure follows temperature (course sample 15c).
- **Adiabatic choked blowdown vs closed form** — Mass depletion through the launch/vent orifice while choked.
- **Course sample 15: final temperature** — Integrating the professor's data (inlet T = 300 + 40a, E = 354.2 kJ, Q = -40 kJ) must land on 550 K.
- **Course sample 15: final pressure** — Ideal-gas law at the shut-off state.
- **Tank mass conservation (post-processed)** — Max |residual| / mass admitted over a fill + hold + vent run (trapezoid integration of saved flows).
- **Tank energy conservation (post-processed)** — Max |residual| / max(|dU|, H_in).  Integrals are computed AFTER the solve, not inside it.
- **Whole-system energy (compressor + aftercooler + tank)** — Big control volume around all three devices: internal streams cancel (course method H step 5).
- **Energy residual is quadrature error (O(dt^2))** — Doubling the output sampling cuts the residual ~4x, proving it comes from the trapezoid rule used in post-processing, not from the ODE solution.
- **Entropy generated in the tank >= 0** — Total tank S_gen = 2.800 J/K (mixing of hot inflow + heat transfer across a finite dT).
- **Stored exergy cannot exceed electrical work** — Expected column = W_elec up to the instant of peak stored exergy (t = 31.6 s); calculated = peak ΔΦ. Ratio = 0.470 (second-law efficiency of charging at that instant). Holds at all saved times.
- **RK4 time-step convergence order** — Independent fixed-step RK4 vs the adaptive DOP853 reference; errors at dt = 2s: 2.71e+00 Pa, 1s: 1.34e-01 Pa, 0.5s: 7.31e-03 Pa, 0.25s: 4.26e-04 Pa
- **RK4 (dt = 0.05 s) vs DOP853 final pressure** — Two different integrators agree.
- **Solver tolerance independence** — Results do not change materially with solver settings.
- **Launcher: control-mass energy balance** — Gas in tank + cylinder is a closed adiabatic system.
- **Launcher: piston work-energy balance** — Boundary work splits into atmosphere push-back, kinetic energy, friction and height.
- **Launcher: useful work <= exergy decrease** — Second law: the catapult cannot extract more than the stored exergy drop.
- **Launcher reversible limit = polytropic work (n = k)** — With an unrestrictive valve the expansion approaches reversible adiabatic (cheat sheet C). Relative gap for CdA = 1e-4, 2e-4, 4e-4 m^2: 6.38%, 1.81%, 0.47%
- **Launcher: valve losses vanish as the valve opens** — Monotonic approach to the reversible result (throttling irreversibility decreases).
- **Launcher: entropy generated >= 0** — Throttling through the launch valve is irreversible.
- **ISA at 1000 m: pressure** — U.S. Standard Atmosphere 1976 table value.
- **ISA at 1000 m: density** — Table value; R = 287.0 vs 287.05 accounts for the small difference.
- **ISA at 2000 m: pressure** — U.S. Standard Atmosphere 1976 table value.
- **ISA at 2000 m: density** — Table value; R = 287.0 vs 287.05 accounts for the small difference.
- **ISA at 3000 m: pressure** — U.S. Standard Atmosphere 1976 table value.
- **ISA at 3000 m: density** — Table value; R = 287.0 vs 287.05 accounts for the small difference.
- **Battery: pack heat = sum of cell heats** — Series/parallel resistance consistency (4S2P).
- **Battery: chemical power = terminal power + Joule heat** — Electrical energy balance on the pack.
- **Drivetrain energy balance** — Every watt is accounted for.
- **Propeller static thrust (momentum theory)** — Actuator-disk closed form.
- **Propeller CV energy: shaft work -> slipstream KE** — SSSF energy equation with delta h = 0 and delta KE retained.
- **Propeller CV momentum** — Momentum balance on the stream tube.
- **Course well-stirred tank T at 10 min** — Same first-order ODE as the battery/ESC/motor models; course solution table (rounded to 0.1 °C).
- **Course well-stirred tank T at 20 min** — Same first-order ODE as the battery/ESC/motor models; course solution table (rounded to 0.1 °C).
- **Course well-stirred tank T at 30 min** — Same first-order ODE as the battery/ESC/motor models; course solution table (rounded to 0.1 °C).
- **Course well-stirred tank T at 60 min** — Same first-order ODE as the battery/ESC/motor models; course solution table (rounded to 0.1 °C).
- **Flight model time-step convergence (first order)** — Semi-implicit Euler: position differences 0.293 m and 0.147 m after 20 s.
- **Flight energy ledger closes** — Chemical energy released is fully split into heat, propeller losses and thrust work.

## Mission achievability (scripted flights replayed through the browser path)

| Mission | Plan | Success | Score | Time [s] | Replay identical |
|---|---|---|---|---|---|
| M1 | standard | True | 85.3 | 142.7 | True |
| M3 | 1.0 kg trainer | True | 66.1 | 133.8 | True |
| M3 | 2.0 kg cargo + high-lift wing | True | 86.1 | 133.5 | True |
| M4 | fast (22 m/s) | True | 74.8 | 80.2 | True |
| M5 | full power (20 m/s) | True | 68.7 | 123.7 | True |
| M5 | managed (13 m/s, throttle ≤ 0.6) | True | 69.3 | 167.8 | True |
| M6 | economy (12 m/s) | True | 92.0 | 282.8 | True |
| M7 | glide | True | 76.7 | 59.7 | True |

Mission 2 strategy sweep: 27 of 480 strategies succeed.
