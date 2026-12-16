# Incident: runaway memory use during development (16 Dec 2026)

## What happened
On the night of 16 December 2026, one Python process grew to about 45 GB on a 24 GB machine. The machine froze and
the process had to be killed by hand.

## Evidence
- macOS memory-pressure reports (`/Library/Logs/DiagnosticReports/JetsamEvent-2026-12-16-*.ips`, 13 reports from
  03:20 to 04:18 PST) name the process as `Python`, PID 49347.
  - It used 37.6 GB at 03:20 and levelled off at 40.6 GB from 03:39.
  - Its CPU time stopped increasing after 03:39 (2,432 s). The process was stalled and thrashing memory, not
    computing.
- The development session log shows that at 02:20 PST a full validation run (`run_all()`) was started with the code
  read from stdin (`python -`).
  - It exceeded the tool's 5-minute timeout and was moved to the background.
  - The follow-up `pkill -f "engine.validation"` killed only the wrapper shell. The Python child's command line was
    just `python -`, so it did not match the pattern and the process was orphaned.
  - The CPU time in the macOS reports is consistent with a 02:20 start.
- The Streamlit server started at 04:26 for screenshots was not the cause: the runaway process was already at 37.6 GB
  an hour before the server started.

## Root causes
1. **Solver stall at the orifice singularity.** Near equal pressures, the subsonic orifice law behaves like
   ṁ ∝ √ΔP, so its slope is infinite at ΔP = 0.
   - The validation version of 02:20 contained a "reversible limit" check that ran the catapult with a very large
     launch valve (C_dA ≥ 5 × 10⁻⁴ m²) and a tiny dead volume. Tank and cylinder pressures equalise almost
     instantly, and LSODA's step size collapsed.
   - With `dense_output=True`, the solver stores one interpolant per step, so memory grew without bound.
   - The check was removed at 02:35, but the process already running it was never stopped.
2. **Stick-slip chattering.** A shuttle that comes to rest mid-stroke sits exactly on the switch of the
   Coulomb-friction model (v = 10⁻⁹ m/s). The solver cannot advance past it and stalls the same way.
3. **No upper bound on solver work.** Nothing limited the time or memory of a single ODE solve.
4. **Process hygiene.** Long computations were run in the foreground without a watchdog, and process cleanup was not
   verified by PID.

## The same bug was reachable from the app
A sweep of all 288 extreme combinations of the Lab's catapult sliders (tank 150–1500 kPa, bore 20–60 mm,
valve 10–400 mm², stroke 1–4 m, rail 0–25°, aircraft 1–5 kg) showed that 89 combinations would have run away.
Every low-pressure tank case was affected. In the running app, that would have grown the Streamlit server's memory
the same way.

Two problems in the tank fill:
- Very long runs with a large vent were slow, for the same √ΔP reason.
- A strong external cooler could drive the gas below 0 K, reporting negative temperatures and pressures.

## Fixes
| Fix | File | Effect on results |
|---|---|---|
| Hard work budget on every ODE solve (`SolverWorkLimit` after 100,000 evaluations for a launch, 2,000,000 for a fill) | `engine/solver_guard.py`, `launcher.py`, `tank_system.py`, `tank_generic.py` | None. Normal runs use under 4 % of the budget (largest launch in the sweep: 3,488 evaluations; largest fill: 282,403) |
| Orifice flow linear in ΔP inside a 0.1 % band, 1 − P_low/P_high < 10⁻³, continuous with the exact law at the band edge | `engine/valves.py` | Baseline launch unchanged to ≥ 4 significant figures (21.9357 m/s; W_b = 849.66 J; residuals 9.9e-7 and 8.2e-7); validation 51/51 |
| Terminal "shuttle stopped" event: a shuttle that comes to rest mid-stroke is a failed launch, reported with its stopping distance (no restart is modelled) | `engine/launcher.py` | New message; previously these inputs hung |
| Run stops with a warning if the gas temperature falls to 100 K; warning above 1000 K (constant-c_p model limit) | `engine/tank_system.py` | New warnings; previously invalid states were reported silently |
| Lab, Compare and Fly screens show the error message instead of hanging or crashing | `screens/lab.py`, `compare.py`, `flight.py` | |
| Free Flight limited to 30 minutes; the Recorder keeps the 25 most recent flights | `screens/flight.py`, `screens/debrief.py` | Bounded session memory |

## Verification
All checks were run under a watchdog that kills the process group above 1.5–3 GB or a time limit.

| Check | Result | Peak memory |
|---|---|---|
| 288 catapult slider extremes | All complete, ≤ 0.05 s each, 207 launch, 81 report a failed launch | 85 MB |
| Configurations that originally ran away | Complete in 0.04 s | |
| 13 tank-fill extremes | All complete. Slowest: 4.5 s for a 2-hour run with a large vent (previously ≥ 28 s and stopped by the budget) | 92 MB |
| Validation suite | 51/51 | |
| pytest | 105 passed, including 7 new regression tests for these cases | 183 MB |
| All 13 screens (AppTest) | 0 exceptions | |

## Working rule adopted
Every long computation now runs under a watchdog with memory and time limits, and every cleanup is verified by PID.
