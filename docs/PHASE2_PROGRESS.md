# AEROTHERM — Phase 2 progress log (UX / game redesign / performance)

Purpose: let development resume after a context reset. Update after every major step.
Rules in force (from the user): no external publishing/pushing; checkpoint before big changes; never claim
unverified results or unmeasured frame rates; heavy runs only under the watchdog (< 2 GB per process,
`python /private/tmp/claude-501/s/563467108016/scratchpad/wd.py LIMIT_MB LIMIT_S -- cmd`, recreate it if the scratchpad was wiped);
one expensive validation process at a time; preserve physics + assignment requirements.

## Checkpoints (local git only, no remote)
| Tag / commit | What |
|---|---|
| `phase1-checkpoint` (170069f) | Phase 1 complete, after the memory-incident fixes (105 tests, 51/51 validation) |

Restore: `git checkout phase1-checkpoint -- <path>` (single file) or `git stash && git checkout phase1-checkpoint`.

## Priority order (user's)
P1 performance → P2 main menu/navigation → P3 Beginner/Engineering modes → P4 Hangar → P5 tutorial →
P6 no info dumps → P7 Learn lessons → P8 Thermal Vision → P9 Missions → P10 Lab → P11 Debrief →
P12 progression → P13 Professor demo → final verification + deliverable updates.

## P1 — flight performance

### Diagnosis (code inspection of components/flight/main.js, before changes)
Lag candidates (memory issue was a separate solver problem, fixed in phase 1 — see INCIDENT_MEMORY.md):
- 11 canvas gauges redrawn every frame (`drawInstruments`) + canvas resized whenever clientWidth changes.
- ~290 draw calls of static scenery: 40 clouds × 6 separate transparent spheres (240), ~30 runway-marking meshes, 9 hangar meshes.
- 200×200 terrain, antialias on, pixel ratio up to 2 on Retina, full-width 740 px canvas.
- Per-frame allocations (Vector3 clones in the camera, `new THREE.Color` for the background every frame).
- `updatePanels` rebuilds innerHTML every 6 frames; inspector creates a new <canvas> each update; thermal tags call
  getBoundingClientRect per component per frame.
- Physics accumulator not clamped after the 40-step cap → catch-up spiral after any slow frame.
- `dispose()` released the renderer but not geometries/materials/textures.
- Skin materials always `transparent: true` (even at opacity 1) → transparent sort path.
- Streamlit side: no reruns during flight (setStateValue only at end of flight) — confirmed by inspection.

### Root cause found (measured)
**Zombie animation loops.** The flight component never stopped its requestAnimationFrame loop when Streamlit
unmounted it (page navigation), and returned no cleanup function. Every visit to Fly left a full 3D world rendering
in the background with its own WebGL context; the Lab animator had the same flaw. Measured in headless Chrome
(Metal GPU, 1440×900 @2×) by navigating Fly → Menu three times in-app:

| | before | after |
|---|---|---|
| main-thread work on the Menu page after leaving Fly (visit 1 / 2 / 3) | 86 / 124 / 158 ms per s | 0.1 / 0.1 / 0.1 ms per s |
| main-thread work on Fly (visit 1 / 2 / 3) | 94 / 137 / 154 ms per s (grows) | 63 / 66 / 62 ms per s (flat) |
| active animation loops after leaving Fly | grew by one per visit (not counted then) | 0 |

The user's default browser is Safari (checked LaunchServices). Safari caps live WebGL contexts and is more sensitive
to background GPU work, so accumulated loops are the most likely cause of the lag the user saw. A single fresh
visit was already 60 fps headless in both Chrome and WebKit, so a one-visit test could not show it.

### Single-visit measurements (headless, 1440×900, device pixel ratio 2, aircraft at full throttle)
| | before | after (High) | after (Automatic) | after (Performance) |
|---|---|---|---|---|
| Chrome fps / p95 frame | 60 / 16.7 ms | 60 / 16.8 ms | 60 / 16.8 ms | 60 / 16.8 ms |
| Chrome main-thread task time per frame (chase cam) | 1.64 ms | 1.15 ms | 1.11 ms | 0.99 ms |
| Chrome script time per frame | 1.15 ms | 0.75 ms | 0.70 ms | 0.64 ms |
| draw calls (renderer.info) | not instrumented (≈300 by mesh count) | 26 (32 in Thermal) | 26 | 26 |
| triangles | not instrumented | 169k | 84k (1.75× scale) | 36k |
| WebKit fps / p95 (Safari engine, Playwright build) | 59.8 / 19 ms | not re-measured | | |

Limits of these numbers: headless browsers on an M4 Pro; GPU time is not measured directly; a real Safari window
was not available to automation (needs "Allow Remote Automation"). The in-app readout (press **I**) shows the
user's real numbers.

### What was changed (components/flight/main.js unless noted)
- Cleanup returned to Streamlit + per-frame `isConnected` check → loop disposes itself after leaving the page.
  Full teardown: geometries, materials, textures, render lists, `forceContextLoss()`, observers, listeners.
- Global loop registry `window.__AT_LOOPREG` / `__AT_LOOPS` (flight + lab) shown in the diagnostics readout.
- Lab animator (components/lab/lab.js): same cleanup + self-stop; inspector HTML rebuilt only when it changes.
- Graphics presets Performance / Balanced / High / Automatic (Settings page; `?quality=` URL override; default Automatic).
  Automatic = Balanced geometry + render-resolution scaling (0.75×…min(DPR,2)): down a step after 2 s below 50 fps,
  up a step after 8 s at ≥ 57 fps and ≥ 20 s since the last step down.
- Batching: clouds → 1 instanced mesh (was 240 meshes); runway marks → 1 (was ~30); hangars → 3 (was 9).
- No per-frame allocations (camera vectors, background colour); skin materials use the transparent path only in
  Thermal/X-Ray; DOM writes only on change (innerHTML/style caches); thermal tags use transforms with cached sizes.
- Instruments at device resolution, redrawn at 15/20/30 Hz by preset, responsive (lower-priority gauges drop on narrow
  windows instead of clipping). Panels refresh every 160–250 ms.
- Physics: fixed 120 Hz unchanged; max 40 steps/frame and the excess is dropped (no catch-up spiral); render
  interpolation between the last two physics states (smooth at 60/120/30 fps). Browser vs Python replay still agrees
  (2.6e-7 relative, 1,312-step flight).
- Rendering skipped while the simulator is scrolled out of view (IntersectionObserver).
- Keyboard: all held keys released when focus leaves the simulator; "Click the simulator to use the keyboard" hint.
- FPS / diagnostics readout (I key, FPS button, Settings toggle, `?fps=1`): fps, p95 frame time, JS ms/frame, preset,
  render scale, draw calls, triangles, physics steps/s, skipped sim time, active loops. `host.__api.diag()` for tests.
- Layout: right column (live data + Thermal legend) capped above the throttle lever; inspector top-left;
  backdrop-filter blur removed (costly over WebGL); Streamlit toolbar set to minimal (`.streamlit/config.toml`).
- Component caches keyed to the JS file timestamp (no server restart needed after JS edits).

### Status
- [x] fixes implemented and measured (above). pytest 105 passed after the changes.
- Test scripts (scratchpad, not in repo): pw_fps.py (fps + CPU/frame), pw_nav.py (navigation loops), pw_func.py
  (keys, takeoff, thermal, focus, end-of-flight replay, screenshots).
