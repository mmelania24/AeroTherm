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
| `p1-performance` (3fe01a7) | P1 performance fixes (zombie loops, presets, batching, diagnostics) |
| `p2-p4-shell-hangar` | P2 menu/navigation shell, P3 modes, P4 hangar builder + garage, P5 tutorial engine, P12 progression, shared 3D model |
| `p7-lessons` (036d597) | P7 14 interactive lessons, flight pause menu (Esc/P), Beginner HUD, tutorial flight/debrief hooks |
| `p8-p11` (134253e) | P8 Thermal Vision explanations, P9 campaign storyline + flight coach, P11 debrief summary + change-one-decision re-run |
| `p10-lab` (d6dcbc9) | P10 Experiment Lab: control console, what-changed explanations, guided experiments, Engineering Details |
| `p13-demo` (1a9a94d) | P13 Professor demo: ten steps, real pre-configured scenes, live numbers, presenter clock |
| `p6-memory` (1c16e22) | P6 page headers everywhere, chart legends, bounded flight-recorder memory |
| `final-deliverables` | Screenshots 01–23 regenerated, report/presentation/code PDF/README/checklist updated, Sankey + label polish |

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

## P2 — main menu, navigation shell (done, verified)
- `app.py` rewritten: hidden `st.navigation`, sticky top bar on every page (brand, Home, Back via `ss.nav_hist`, Mode
  Beginner/Engineering, Show Me the Math toggle, Settings, Help popover with page help + "Replay the tutorial").
- Home (`screens/home.py`): 3D hangar menu scene (`components/menu3d/menu.js`, `components/menu_scene.py`) with the
  active aircraft on a turntable (drag to orbit, wheel zoom, click a part for its description), seven tiles
  (Start Campaign, Build Your Aircraft, Free Flight, Interactive Lessons, Experiment Lab, My Aircraft, Engineering
  Center) + Professor Demo; tile status lines come from real session data.
- Engineering Center (`screens/engineering.py`): lab, investigations, validation, wind tunnel, comparison, debrief,
  docs (`screens/docs.py` renders the markdown docs), demo.
- Verified: AppTest over all 16 pages, 0 exceptions; home screenshot checked.

## P3 — Beginner / Engineering modes (done, verified)
- `viz/ui.py`: `mode()`, `set_mode()` (keeps the top-bar control in step), `eng()`, `math_on()`, `say()`, `eng_only()`,
  `page_header()`, `next_step()`, `callout()`, `require_complete_build()`.
- Mode only changes presentation; switching never resets the build, lab results or flights (AppTest checked).
- `solution()` worked-math expanders open automatically when Show Me the Math is on.

## P4 — Hangar builder + garage (done, verified in browser)
- `game/garage.py`: garage of saved aircraft (`ss.garage`, `ss.active_id`; `ss.build` stays authoritative for the
  active one), presets The Racer / Voyager / Workhorse / Rescuer / ADT Challenger (all pass pre-flight), livery
  (12 paints, stripes, original decals, name, ID), `stats()` (engine numbers for complete builds, only mass/CG/energy
  for incomplete ones), `swap_deltas()` (real recalculation, better/worse per stat), `compatibility()`, `geometry()`.
- `components/shared/aircraft3d.js`: one parametric Three.js aircraft (lathe fuselage with livery texture, cambered
  tapered wings, tails, gear variants, motor/battery/ESC/cooling/payload sized from the parts) used by the menu,
  the hangar and the flight simulator (so the customised aircraft is the one that flies).
- `components/builder/builder.js` + `components/builder_ui.py`: inventory (Airframe/Power/Systems/Paint tabs, drag
  cards), 3D assembly (glowing attach rings, hologram preview, animated snap, exploded view, see-through, turntable,
  zoom), part detail with ▲▼ deltas, stats panel (mass, CG bar, energy, endurance, P/W, stall, top speed, thermal
  margin, pre-flight checks, "What changed"), paint shop.
- `screens/hangar.py`: Build From Scratch / Customize a Preset / Save a copy; engineering details behind a toggle in
  Beginner mode. `screens/garage.py` (My Aircraft): activate, edit, rename, duplicate, delete, compare, progress.
- Pages that need a flyable aircraft (Flight, Lab catapult tab, Wind Tunnel) show a "not finished yet" message with
  the missing parts instead of crashing (AppTest with motor+battery removed: 0 exceptions, guard shown).
- Verified: pw_build.py (scratch build, 9 installs → 100 %, stats/deltas correct, no JS errors); flight with the shared
  model at 1440×900 @2×: 60 fps, p95 16.8 ms, JS 0.64 ms/frame (Automatic) / 0.83 ms (High), 56 draw calls
  (62 in Thermal), browser-vs-Python replay difference 2.6e-7; screenshots of chase/orbit/inspection cameras checked.

## P5 — tutorial engine (done; flight and debrief hooks added with P7/P11)
- `viz/ui.py` TUTORIAL: ten steps checked against real session state, banner on every page (Go to, Skip step, Hide),
  Replay from Help. Skipping a build step fills in default parts; skipping the flight step never invents a flight.
- Hooks: `ss.tut_flight_open` set by screens/flight.py; `ss.tut_debrief_seen` set by screens/debrief.py.

## P12 — progression (done, verified by AppTest)
- `game/progress.py`: achievements evaluated from real flight replays / mission results / lab tank / garage; personal
  bests; cosmetic unlocks only (paints, decals) — academic content is never locked.

## Flight HUD additions (with P7, verified in browser: pw_pause.py)
- Pause overlay (Esc / P): summary (time, distance, Wh, battery %, closest-to-limit part) + Resume / Restart / Help /
  End flight. Time frozen while paused. `reset()` restores `ENV` from the launch data (fixes Mission 5's cooling failure
  persisting after Restart — a real phase-1 bug).
- Beginner HUD: 8 plain rows + 6 gauges (incl. "NEAR LIMIT"); "Show all engineering data" link; X-Ray/Exploded/
  speed/FPS buttons hidden in Beginner; `sim.setMode` switches live on a same-sid re-render (no restart).

## P7 — interactive lessons (done, verified: AppTest walk-through + screenshots)
- `game/lessons.py`: 14 lessons (compress, efficiency, aftercooler, tankfill, throttle, choked, exergy, catapult, i2r,
  chain, prop, lumped, speed, hotday). Predictions and challenge checks are computed from the engine.
  Lesson 13 was reframed to energy per km (the engine shows minimum *power* at the lowest safe speed, so the original
  "slower uses more power" premise was false for these aircraft).
- `screens/learn.py`: lesson map + Predict → Experiment → Observe → Understand → Challenge; ▲▼ deltas; math expander.
  The old Learn page is kept as `screens/learn_reference.py` ("Course Reference", in the Engineering Center).
- `tests/test_lessons.py`: 140 tests.

## P8 — Thermal Vision explanations (done, verified: pw_tv.py)
- Inspector tabs Explain / Energy flow / History / Math (Beginner opens Explain, Engineering opens Math). Explain gives
  the state (over limit / heating with computed time-to-limit / warming / cooling / steady), cause, cooling, tips and
  a comparison table; energy-flow particles toggle.

## P9 — missions (done, verified: pw_campaign.py, pw_coach.py)
- Campaign page: chapters with a fictional team story (`game/missions.STORY`), objective chips, mini route maps
  (`mission_map_svg`), "Next up", Brief & fly (sets the mission, opens Fly).
- In-flight coach: contextual, non-repeating hints (min 3 s, max 8 s) logged as events; Settings toggle `hints`.

## P10 — Experiment Lab (done, verified: tests, AppTest walk-through, browser pw_lab.py + pw_lab_guided.py)
- `screens/lab.py` rebuilt as equipment: page header, Guided-mode and Engineering-Details toggles, Undo / Reset,
  CONTROL CONSOLE (8 switches/dials, keys `lab_p_*`, live re-run via on_change; `ss.lab_sync` re-reads the config),
  "What changed / Why / Fair test? / Limit" panel, the animated rig, gauge KPIs (Beginner 5, Engineering 8),
  "Use the charged tank" tabs (catapult, Mission 2, save/export — unchanged), Engineering Details tabs (Equations &
  substitutions, Mass & energy balance, Detailed graphs, SSSF vs transient, Assumptions & solver, All rig settings).
- `game/labexp.py`: change grouping (day = T_amb+T_in+T0 together; switch; vent), `metrics()`, `explain()` whose "why"
  sentences are emitted only when the comparison supports them (same cut-off reached, no vent, signs checked against
  the computed numbers); multiple simultaneous changes are reported but not attributed. Console mapping
  (`PANEL`, `panel_values`, `panel_overrides`). Six guided experiments; `exp_answer` decides the right option from the
  two runs. Started experiment tracked in `ss.lab_exp_run`; completions in `ss.lab_exp_done` (+ Lab Technician
  achievement).
- `components/lab/lab.js`: highlight boxes for changed components + "CHANGED:" tag, instrument panel (motor power,
  compressor exit T₂ with red zone, tank pressure with rating zone and cut-off mark, tank temperature) and lamps,
  motor and valve inspectors, label/arrowhead layout fixes, status no longer says "over limit" while stopped.
- Engine: only `FILL_ATOL` named (same values); no numerical change.
- Measured engine facts used in explanations (defaults, 800 kPa cut-off): η 0.65→0.85: 8.27→6.54 kJ; ε 0→0.9:
  25.2→34.1 g stored, T₂ unchanged; ṁ 0.5→2.0 g/s: final P 694→595 kPa; hot day 15→40 °C: same energy 7.31 kJ
  (U = c_v PV/R), 32.7→30.1 g; switch off: 2975 kPa > 1200 kPa rating.

## P11 — debrief (done, verified: apptest_debrief.py, pw_debrief.py)
- Summary first (verdict, 8 KPIs, what went well / what limited you, Sankey, next suggestion); "Change one decision"
  re-runs the same control log with one change (`game/whatif.py`); detail tabs behind the Engineering toggle.

## P13 — Professor Demo (done, verified: apptest_demo.py, pw_demo.py)
- `screens/demo.py`: ten steps (build, trade-offs, Category 6, fly, Thermal Vision, equations, mission, compare,
  validation, investigations), each with Do / Say callouts, "Set up this scene and open …" (real pre-configured
  state: demo aircraft added through `game.garage`, lab experiment preset, catapult tank from a real fill), live
  numbers per scene, Load-the-whole-demo, Switch back to the previous aircraft, presenter clock (`st.fragment`).
- `viz/cached.py`: bounded shared caches (validation 1, investigations 8, fills 16) used by demo/validation/
  investigations pages.

## P6 sweep + memory (done, verified: pytest, all-pages AppTest, pw_sweep.py, pw_soak.py)
- page_header + next_step on every remaining page; badges/context lines only in Engineering mode (flight, debrief,
  campaign); multi-series chart legends moved below the axis title (pixel-based offset in `viz/plots.line`).
- Memory: `engine/replay.compact_log` stores the flight input log as a float64 array (143 s flight: 6.01 → 1.18 MB;
  replay bit-identical, test in `tests/test_whatif.py`); recorder keeps 25 flights; lab cases capped at 50;
  achievements latched (`ss.ach_latched`); session save/load includes garage and progress (`tests/test_state.py`).
- Soak (6 rounds: fly → end → debrief → lab change → demo): server RSS 90 MB at start, 217 after round 1, then
  209–216 MB. After the final screenshot + sweep session (≈ 20 browser sessions incl. 4 flights): 210 MB.

## Final deliverables (done)
- `scripts/screenshots.py` rewritten for the redesigned UI (each job clicks the real controls; fails loudly):
  01–18 regenerated (11 Temperatures, 12 Energy, 13 Validation via "Show all engineering tabs"), new 19 lab What
  Changed (one drag 0.70 → 0.90), 20 guided experiment, 21 Thermal Vision inspector, 22 lesson, 23 Professor Demo.
- Report (`make_report.py`): Fig. 1 caption for the mid-fill baseline (t = 19.8 s), memory paragraph in §4, §8
  rewritten for phase 2 with Figs. 11–15 (dynamic figure numbers). 15 figures, 51/51 validation.
- Presentation: memory bullet on the numerics slide, new "Interactive laboratory" images, new "Learning by doing"
  slide (14 slides). Code PDF regenerated (13,775 lines; 🔒 and full-width = substituted for printing).
- README (run, how to play, screens, memory safety, 287 tests), REQUIREMENTS_CHECKLIST (phase-2 rows, solver row
  corrected to DOP853 rtol 1e-10), docs/VALIDATION.md regenerated (51/51).
- Polish: Sankey labels without halo + links tinted by source (`viz/plots.sankey_tint`), stick/throttle labels with a
  dark outline, lab state labels ②/③ moved off the dashed CV borders.

## Tests
- `tests/test_garage.py` (14 tests: presets flyable, stats = engine, partial mass = engine mass when complete,
  incomplete builds show no invented numbers, swap deltas = recalculated differences, garage lifecycle).
- `tests/test_missions_and_studies.py::test_hangar_presets_valid` now reads presets from `game.garage`.
- `tests/test_lessons.py` (140), `tests/test_whatif.py` (6), `tests/test_labexp.py` (20).
- pytest: 285 passed (28.7 s, 234 MB peak) at p10-lab; 287 passed (29.4 s, 256 MB peak) at final.
- All-pages AppTest: 17 pages × both modes (34 runs), 0 exceptions (Engineering mode confirmed applied).
- Browser sweep (pw_sweep.py): 17 pages, 0 exceptions, 0 clipped buttons, 0 JS errors.

## Fix: home and Engineering Center cards did not navigate (reported by the user)
- Cause: each card is static HTML; its real `st.button` (opacity 0) was meant to cover the card, but the button's
  element container stayed in the flow with zero height, so the button sat in a 40 px strip *below* the card; a click
  on the card hit `.at-tile-d` text. Streamlit's −1rem markdown margin also let the card hang 16 px below its container.
- Fix (CSS only, `viz/theme.css`): the button's element container (`st-key-go_*` / `st-key-eng_go_*`, plus a `:has`
  fallback) is absolutely positioned over the whole tile; markdown margin 0 inside tiles, −1rem on the tile to keep
  the old spacing. Hover: pointer, cyan (amber for the demo card) glow, 3 px lift; press: scale 0.985 + brightness;
  focus ring stays while the next page loads. Same mechanism as the tutorial buttons (`st.button` → `st.switch_page`).
- Verified in a real browser by mouse clicks at the centre and near each corner: 8 home cards × {Beginner,
  Engineering} × {before, after skipping the tutorial}, returning by Back and Home alternately (mode and tutorial
  state persist); 9 Engineering Center cards × both modes with Back; cards during an active tutorial; 8 cards in
  WebKit (Safari engine). 56/56 + 11/11 + 9/9 checks; page sweep 17 pages, 0 exceptions, 0 clipped, 0 JS errors.

## Next
All P1–P13 items and the final deliverables are done. Nothing is published or pushed (no remote). Possible follow-ups
only if the user asks: FPS re-measure in Safari on the user's machine; deployment (needs explicit permission).
