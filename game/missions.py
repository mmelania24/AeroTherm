"""
MISSION ENGINE: definitions, success criteria and engineering scores.

Every threshold below was chosen from runs of the real models (see investigations/verify_missions.py,
which flies each flight mission with the scripted autopilot and sweeps the Mission 2 strategy space).
Scores are engineering metrics, not arcade points; each formula is shown to the player.

Flight-mission evaluation is done on the AUTHORITATIVE PYTHON REPLAY of the browser flight
(engine/replay.py), never on numbers reported by the browser.
"""
from __future__ import annotations

import math

import numpy as np

from engine.tank_system import FillConfig, simulate_fill
from engine.terrain import height
from engine.aircraft import level_flight

K0 = 273.15


def _ring(x, z, agl, r=16.0):
    """Checkpoint ring placed `agl` metres above the local terrain (world coordinates for the 3D scene)."""
    return dict(x=float(x), y=float(height(x, z) + agl), z=float(z), r=float(r))


# ======================================================================================================
# MISSION 2 (LAB): UNDER PRESSURE
# ======================================================================================================
LAB_MISSION = dict(
    id="M2", title="Mission 2: Under Pressure",
    briefing=("The ADT catapult needs its 5-litre receiver charged **within 45 s** of the compressor starting, and the "
              "tank must still hold **at least 640 kPa (abs) at t = 105 s** when the launch crew is ready. After "
              "cut-off the compressed air cools toward ambient through the tank wall, so its pressure sags (rigid tank, "
              "ideal gas: P = mRT/V falls with T at constant m). The rig's compressor discharge is rated for "
              "**300 °C**, and the relief valve opens at 1000 kPa. Choose the compressor model, mass flow, aftercooler "
              "effectiveness and cut-off pressure."),
    criteria_text=["Cut-off reached in ≤ 45 s", "P_tank(105 s) ≥ 640 kPa abs", "Compressor discharge T₂ ≤ 300 °C",
                   "Tank never above 1000 kPa abs"],
    concepts=["SSSF compressor work Ẇ = ṁ(h₁ − h₂)", "aftercooler heat rejection", "USUF tank filling",
              "heat loss after cut-off (pressure sag)", "trade-off: hotter fill vs. cooled fill"],
    score_text=("score = 40·min(1, η_II/0.60) + 30·min(1, (300 °C − T₂,max)/50 K) + 30·min(1, 5.0 kJ / W_elec). "
                "η_II = non-flow exergy stored / electrical work in (Beyond AME 310, Borgnakke Ch. 8); W_elec is the "
                "electrical energy drawn; 5.0 kJ is a stretch target just below the best feasible value found in the verification sweep (5.76 kJ, 27 of 480 strategies succeed)."),
    P_hold_min=640e3, t_fill_limit=45.0, t_check=105.0, T2_max_C=300.0, P_relief=1000e3, V_tank=0.005,
)


def lab_mission_config(m_dot, eta, eps, P_cut) -> FillConfig:
    return FillConfig(m_dot_rated=float(m_dot), eta_s=float(eta), eps_ac=float(eps), P_cutoff=float(P_cut),
                      t_fill_max=LAB_MISSION["t_fill_limit"], t_end=LAB_MISSION["t_check"], hA=1.5, clearance=0.02,
                      V_tank=LAB_MISSION["V_tank"], P_tank_limit=LAB_MISSION["P_relief"],
                      T2_limit=LAB_MISSION["T2_max_C"] + K0, n_out=800)


def evaluate_lab_mission(m_dot, eta, eps, P_cut):
    M = LAB_MISSION
    if P_cut >= M["P_relief"]:
        P_cut = M["P_relief"] - 1.0      # the relief valve physically caps the cut-off setting
    res = simulate_fill(lab_mission_config(m_dot, eta, eps, P_cut))
    s = res.summary
    t_cut = s["t_cutoff"]
    reached = t_cut is not None and t_cut <= M["t_fill_limit"] - 1e-6
    P_check = float(np.interp(M["t_check"], res.t, res.data["P"]))
    T2c = s["T2_max"] - K0
    Pmax = s["P_max"]
    c1 = reached
    c2 = P_check >= M["P_hold_min"]
    c3 = T2c <= M["T2_max_C"]
    c4 = Pmax <= M["P_relief"] + 1.0
    success = c1 and c2 and c3 and c4
    W = s["W_elec_total"]
    sc = (40 * min(1.0, max(s["eta_II"], 0.0) / 0.60) + 30 * min(1.0, max(0.0, (M["T2_max_C"] - T2c) / 50.0))
          + 30 * min(1.0, 5.0e3 / W if W > 0 else 0.0))
    score = float(sc) if success else 0.0
    rows = [
        dict(Criterion="Cut-off within 45 s", Requirement="t_cut ≤ 45 s",
             Result=f"{t_cut:.1f} s" if t_cut is not None else "not reached", Pass="✅" if c1 else "❌"),
        dict(Criterion="Pressure held at 105 s", Requirement="≥ 640 kPa", Result=f"{P_check / 1e3:.0f} kPa", Pass="✅" if c2 else "❌"),
        dict(Criterion="Compressor discharge temperature", Requirement="≤ 300 °C", Result=f"{T2c:.0f} °C", Pass="✅" if c3 else "❌"),
        dict(Criterion="Relief limit", Requirement="≤ 1000 kPa", Result=f"{Pmax / 1e3:.0f} kPa", Pass="✅" if c4 else "❌"),
        dict(Criterion="Electrical energy used", Requirement="(score)", Result=f"{W / 1e3:.2f} kJ", Pass=""),
        dict(Criterion="Second-law efficiency η_II", Requirement="(score)", Result=f"{s['eta_II']:.3f}", Pass=""),
    ]
    tips = []
    if not c3:
        tips.append(f"T₂ reached {T2c:.0f} °C. Discharge temperature rises with pressure ratio, "
                    "T₂ = T₁ + T₁(r^((k−1)/k) − 1)/η_c, so the end of the fill is hottest. A more efficient compressor "
                    "or a lower cut-off pressure lowers T₂ (the aftercooler is downstream and cannot help T₂).")
    if not c2:
        tips.append(f"The tank sagged to {P_check / 1e3:.0f} kPa. Hot air entering the rigid tank cools after cut-off: at "
                    "constant m and V, P ∝ T. A more effective aftercooler (higher ε) delivers cooler air, so less "
                    "pressure is lost to wall cooling; a higher cut-off also helps but raises T₂.")
    if not c1:
        tips.append("The fill was too slow: time to cut-off ≈ Δm/ṁ, so raise ṁ or lower the cut-off pressure.")
    if success:
        tips.append("All requirements met. Your design balances discharge temperature (compressor efficiency, cut-off "
                    "pressure) against pressure retention (aftercooler effectiveness).")
    tips.append(f"Energy check: W_elec = {W / 1e3:.2f} kJ, of which {s['dU'] / 1e3:.2f} kJ remains as tank internal-energy "
                f"increase, {-s['Q_ac_total'] / 1e3:.2f} kJ was rejected in the aftercooler and {-s['Q_wall_total'] / 1e3:.2f} kJ "
                "through the tank wall (plus motor losses and enthalpy accounting; see the Energy-balance tab).")
    ev = dict(success=success, score=score, rows=rows, analysis=" ".join(tips), P_check=P_check, T2_max_C=T2c,
              t_cut=t_cut, W_elec=W, eta_II=s["eta_II"], strategy=dict(m_dot=m_dot, eta=eta, eps=eps, P_cut=P_cut))
    return res, ev


# ======================================================================================================
# FLIGHT MISSIONS (one flight world; runway x ∈ [−9, 9] m, z ∈ [−300, 0] m, runway heading north = −z)
# ======================================================================================================
ZONE_RUNWAY = dict(x=0.0, z=-80.0, r=80.0)
_CIRCUIT = [(0, -450, 30), (-230, -520, 40), (-250, 100, 40)]

FLIGHT_MISSIONS = {
    "M1": dict(
        id="M1", title="Mission 1: First Flight", difficulty="Beginner",
        briefing=("Take off from runway 36, fly the left-hand circuit through the three checkpoint rings and land "
                  "back on the runway inside the amber landing zone. Watch the battery → ESC → motor energy chain and "
                  "the component temperatures while you fly."),
        brief_short="Take off, pass 3 rings, land in the amber zone.",
        objectives=["Take off", "Pass rings 1–3 in order", "Land in the zone (sink < 3 m/s, wings level)"],
        concepts=["lift = weight in level flight", "power required P = D·V", "energy chain efficiency",
                  "first-law ledger of the aircraft"],
        rings=[_ring(*r) for r in _CIRCUIT], zone=ZONE_RUNWAY, start=dict(mode="runway", x=0.0, z=-10.0, psi=0.0),
        env=dict(dT=0.0, elev=0.0, cooling_factor=1.0, soc0=1.0), time_limit=300.0, require_landing=True,
        score_text=("score = 40 (completion) + 30·landing quality (1 − sink/3 m/s) + 30·energy efficiency "
                    "(E_ref/E_used, E_ref = level-flight energy at the best-range speed for the distance flown, capped at 1)."),
    ),
    "M3": dict(
        id="M3", title="Mission 3: ADT Payload Challenge", difficulty="Intermediate",
        briefing=("Like the SAE Aero Design competition: carry as much payload as you can around the circuit and land "
                  "in the zone. Load the payload in the Hangar (at least 0.5 kg). More payload means more lift is needed, "
                  "so the stall speed, power required and component heating all rise."),
        brief_short="Carry ≥ 0.5 kg payload around the circuit and land.",
        objectives=["Payload ≥ 0.5 kg", "Pass rings 1–3", "Land in the zone"],
        concepts=["W = mg sets CL at a given speed", "V_stall ∝ √(W/S)", "P_req ∝ W^1.5", "payload fraction"],
        rings=[_ring(*r) for r in _CIRCUIT], zone=ZONE_RUNWAY, start=dict(mode="runway", x=0.0, z=-10.0, psi=0.0),
        env=dict(dT=0.0, elev=0.0, cooling_factor=1.0, soc0=1.0), time_limit=360.0, require_landing=True,
        payload_min=0.5,
        score_text=("score = 30 (completion) + 50·(payload / 2.5 kg) + 20·energy efficiency (as in Mission 1)."),
    ),
    "M4": dict(
        id="M4", title="Mission 4: Air Race", difficulty="Intermediate",
        briefing=("Fly the six-gate slalom as fast as you can. Speed costs power (parasite drag power grows with V³), "
                  "and power costs heat: watch the ESC and motor temperatures."),
        brief_short="Six gates, fastest time wins. No landing required.",
        objectives=["Pass all 6 gates in order", "Do not exceed any component temperature limit"],
        concepts=["P_req = ½ρV³SC_D0 + 2W²/(ρVSπeAR)", "thermal time constant τ = mc/hA", "speed vs energy"],
        rings=[_ring(0, -420, 25, 18), _ring(50, -650, 30, 18), _ring(-50, -880, 35, 18), _ring(50, -1110, 40, 18),
               _ring(-150, -1250, 45, 18), _ring(-380, -1100, 45, 18)],
        zone=None, start=dict(mode="runway", x=0.0, z=-10.0, psi=0.0),
        env=dict(dT=0.0, elev=0.0, cooling_factor=1.0, soc0=1.0), time_limit=150.0, require_landing=False,
        t_ref=60.0,
        score_text=("score = 100·min(1, t_ref / t_finish), t_ref = 60 s (≈ course length / 25 m/s); −30 if any component "
                    "exceeded its temperature limit."),
    ),
    "M5": dict(
        id="M5", title="Mission 5: Desert Heat + Cooling Failure", difficulty="Advanced",
        briefing=("A hot day at a high desert strip (ISA + 25 K, field elevation 900 m: lower air density means more "
                  "power for the same lift). The aircraft has been heat-soaked on the ramp: **every component starts at "
                  "50 °C**, only 10 K below the battery limit. Climb to the survey gate at 120 m AGL, then fly the "
                  "circuit and land. "
                  "**At t = 60 s the cooling duct is blocked by debris: forced-convection cooling drops to 10 %.** "
                  "Manage power so that no component exceeds its temperature limit."),
        brief_short="Hot & high. Cooling fails at 60 s. Keep every component below its limit.",
        objectives=["Pass the survey gate (120 m AGL) and the circuit", "Land in the zone",
                    "Battery, ESC and motor stay below their limits"],
        concepts=["lumped model m·c·dT/dt = Q̇_gen − hA(T − T_amb)", "loss of forced convection",
                  "ρ falls with altitude and temperature", "power ↔ heat trade-off"],
        rings=[_ring(0, -650, 120, 22), _ring(-250, -300, 60, 20), _ring(-250, 100, 40)],
        zone=ZONE_RUNWAY, start=dict(mode="runway", x=0.0, z=-10.0, psi=0.0),
        env=dict(dT=25.0, elev=900.0, cooling_factor=1.0, soc0=1.0, T_ground=323.15,
                 cool_fail=dict(t=60.0, factor=0.10)),
        time_limit=420.0, require_landing=True, thermal_required=True,
        score_text=("score = 50 (completion with no limit exceeded) + 50·min over components of the thermal margin "
                    "(T_limit − T_max)/(T_limit − T_amb)."),
    ),
    "M6": dict(
        id="M6", title="Mission 6: Endurance", difficulty="Intermediate",
        briefing=("The pack starts at only 14 % state of charge. Fly two laps of the circuit (six gates) and land "
                  "before the battery is exhausted. Efficient flying (near the best-L/D speed, gentle climbs) wins."),
        brief_short="SOC 14 %. Two laps, then land. Fly efficiently.",
        objectives=["Pass all 6 gates", "Land in the zone", "Do not deplete the battery"],
        concepts=["E = ∫P dt", "best-endurance vs best-range speed", "battery internal resistance losses I²R"],
        rings=[_ring(*r) for r in _CIRCUIT] * 2, zone=ZONE_RUNWAY, start=dict(mode="runway", x=0.0, z=-10.0, psi=0.0),
        env=dict(dT=0.0, elev=0.0, cooling_factor=1.0, soc0=0.14), time_limit=600.0, require_landing=True,
        score_text="score = 40 (completion) + 60·energy efficiency (E_ref / E_used, capped at 1).",
    ),
    "M7": dict(
        id="M7", title="Mission 7: Emergency Glide", difficulty="Advanced",
        briefing=("Motor failure at 120 m, downwind of the field. With no propulsive power the aircraft trades "
                  "potential energy for distance: glide ratio = L/D. Turn back, line up with the runway and land in "
                  "the zone without power. The motor cannot be restarted."),
        brief_short="Engine out at 120 m. Glide to the zone.",
        objectives=["Land in the zone without power", "Sink rate < 3 m/s, wings level"],
        concepts=["energy method: m g Δh = ∫D ds", "glide ratio = L/D", "best glide speed"],
        rings=[], zone=ZONE_RUNWAY,
        start=dict(mode="air", x=450.0, z=600.0, psi=-math.pi / 2, y=120.0, V0=13.0, motor_failed=True),
        env=dict(dT=0.0, elev=0.0, cooling_factor=1.0, soc0=1.0), time_limit=240.0, require_landing=True,
        score_text="score = 50 (safe landing in zone) + 30·(1 − distance from zone centre / zone radius) + 20·(1 − sink/3 m/s).",
    ),
}
# the air start altitude is given above local terrain
FLIGHT_MISSIONS["M7"]["start"]["y"] = float(height(450.0, 600.0) + 120.0)

MISSION_ORDER = ["M1", "M2", "M3", "M4", "M5", "M6", "M7"]

# Campaign storyline (fictional team; the engineering content of each mission is unchanged)
STORY = {
    "M1": ("Chapter 1", "Your aircraft is built. Before the team trusts it with anything, it has to fly a clean circuit and land "
                        "in one piece. Everyone is watching from the hangar door."),
    "M2": ("Chapter 2", "The catapult is the team's answer to short airstrips, but its air tank takes too long to charge. Tune "
                        "the compressor rig in the Lab so the tank is ready in 45 seconds."),
    "M3": ("Chapter 3", "Competition rules reward payload. The team wants to know how much your aircraft can really carry before "
                        "the stall speed and the heat get out of hand."),
    "M4": ("Chapter 4", "A rival team has challenged you to a slalom. Speed is easy. Speed without cooking the ESC is the hard part."),
    "M5": ("Chapter 5", "Field trials at a high desert strip: thin, hot air and a dusty cooling duct. If anything is going to "
                        "overheat, it will happen here."),
    "M6": ("Chapter 6", "Someone forgot to charge the pack. You have 14 % and two laps to fly. Every watt counts."),
    "M7": ("Chapter 7", "The motor has just quit at 120 m and it will not restart. Bring the aircraft home on its wings alone."),
}


def mission_map_svg(mid: str, w: int = 230, h: int = 170) -> str:
    """Top-down map of a flight mission from its real geometry: runway, start, numbered rings, landing zone, route."""
    M = FLIGHT_MISSIONS[mid]
    pts = [(-9.0, 0.0), (9.0, -300.0), (M["start"]["x"], M["start"]["z"])]
    pts += [(r["x"], r["z"]) for r in M["rings"]]
    if M.get("zone"):
        z = M["zone"]
        pts += [(z["x"] - z["r"], z["z"] - z["r"]), (z["x"] + z["r"], z["z"] + z["r"])]
    xs, zs = [a for a, _ in pts], [b for _, b in pts]
    x0, x1, z0, z1 = min(xs) - 40, max(xs) + 40, min(zs) - 40, max(zs) + 40
    sc = min(w / (x1 - x0), h / (z1 - z0))
    ox, oy = (w - sc * (x1 - x0)) / 2, (h - sc * (z1 - z0)) / 2
    X = lambda x: ox + (x - x0) * sc                       # east to the right
    Y = lambda z: oy + (z - z0) * sc                       # north (negative z) up
    el = [f'<rect x="{X(-9):.1f}" y="{Y(-300):.1f}" width="{18 * sc:.1f}" height="{300 * sc:.1f}" fill="#3a4250"/>']
    if M.get("zone"):
        z = M["zone"]
        el.append(f'<circle cx="{X(z["x"]):.1f}" cy="{Y(z["z"]):.1f}" r="{z["r"] * sc:.1f}" fill="none" stroke="#ffb020" stroke-width="1.5" stroke-dasharray="3 2"/>')
    route = [(M["start"]["x"], M["start"]["z"])] + [(r["x"], r["z"]) for r in M["rings"]]
    if M.get("zone"):
        route.append((M["zone"]["x"], M["zone"]["z"]))
    el.append('<polyline fill="none" stroke="#9fb3c8" stroke-width="1" stroke-dasharray="4 3" points="'
              + " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in route) + '"/>')
    seen = {}
    for i, r in enumerate(M["rings"]):
        k = (round(r["x"]), round(r["z"]))
        lab = str(i + 1) if k not in seen else f"{seen[k]}/{i + 1}"
        seen.setdefault(k, str(i + 1))
        el.append(f'<circle cx="{X(r["x"]):.1f}" cy="{Y(r["z"]):.1f}" r="7" fill="#0b1a2e" stroke="#38c6f4" stroke-width="1.6"/>'
                  f'<text x="{X(r["x"]):.1f}" y="{Y(r["z"]) + 3.5:.1f}" font-size="{8 if "/" in lab else 9}" fill="#cfe9f7" '
                  f'text-anchor="middle" font-family="sans-serif">{lab}</text>')
    sx, sz, psi = M["start"]["x"], M["start"]["z"], M["start"].get("psi", 0.0)
    import math as _m
    tri = [(0, -8), (-5, 5), (5, 5)]
    rot = [(X(sx) + a * _m.cos(psi) - b * _m.sin(psi), Y(sz) + a * _m.sin(psi) + b * _m.cos(psi)) for a, b in tri]
    el.append('<polygon fill="#5dff9b" points="' + " ".join(f"{a:.1f},{b:.1f}" for a, b in rot) + '"/>')
    return (f'<svg viewBox="0 0 {w} {h}" width="100%" style="background:#0a1628;border-radius:8px;border:1px solid #1c2a40">'
            + "".join(el) + "</svg>")


def mission_list():
    out = []
    for mid in MISSION_ORDER:
        if mid == "M2":
            out.append(dict(id="M2", title=LAB_MISSION["title"], difficulty="Beginner", where="Lab",
                            brief=LAB_MISSION["briefing"]))
        else:
            M = FLIGHT_MISSIONS[mid]
            out.append(dict(id=mid, title=M["title"], difficulty=M["difficulty"], where="Flight", brief=M["briefing"]))
    return out


def js_mission(M: dict) -> dict:
    """The subset of a mission the browser needs."""
    return {k: M[k] for k in ("id", "title", "brief_short", "rings", "zone", "time_limit", "require_landing") if k in M}


def energy_per_metre_min(p, env):
    """Minimum chemical energy per metre for level flight (best-range speed), J/m: min over V of P_chem(V)/V."""
    best = None
    h = env.get("elev", 0.0) + 30.0
    V = 6.0
    while V < 40.0:
        f = level_flight(p, V, h, env.get("dT", 0.0), 0.8, gear_up=False)
        if f.get("feasible", True) and f["P_chem"] > 0:
            e = f["P_chem"] / V
            if best is None or e < best[0]:
                best = (e, V)
        V += 0.25
    return best if best else (float("inf"), None)


def _energy_ref(p, env, dist):
    """Reference energy: chemical energy to fly `dist` metres level at the best-range speed (ideal pilot, no climb)."""
    return energy_per_metre_min(p, env)[0] * dist


def evaluate_flight(mission_id: str, rep: dict, p: dict, build: dict | None = None) -> dict:
    """Evaluate a flight from the Python replay `rep` (engine.replay.replay output)."""
    M = FLIGHT_MISSIONS[mission_id]
    s = rep["state"]
    env = M["env"]
    rings_ok = rep["rings_passed"] >= len(M["rings"])
    crashed = bool(s["crashed"])
    dist_zone = math.hypot(s["x"] - M["zone"]["x"], s["z"] - M["zone"]["z"]) if M.get("zone") else None
    landed = bool(s["landed"])
    in_zone = (dist_zone is not None and dist_zone <= M["zone"]["r"])
    over = rep.get("first_over", {})
    sink = float(s["touch_sink"]) if s["n_touch"] else float("nan")
    t_end = float(s["t"])
    E_used = float(s["E_chem"])
    rows = [dict(Objective="No crash", Result=s["crash_reason"] or "none", Pass="✅" if not crashed else "❌")]
    if M["rings"]:
        rows.append(dict(Objective=f"Checkpoints ({len(M['rings'])})", Result=f"{rep['rings_passed']} passed",
                         Pass="✅" if rings_ok else "❌"))
    ok = (not crashed) and rings_ok
    if M.get("require_landing"):
        land_ok = landed and in_zone
        rows.append(dict(Objective="Landed and stopped in zone",
                         Result=(f"{dist_zone:.0f} m from centre" if landed else "not landed"), Pass="✅" if land_ok else "❌"))
        ok = ok and land_ok
    if M.get("time_limit"):
        t_ok = t_end <= M["time_limit"] + 1e-6
        rows.append(dict(Objective=f"Within {M['time_limit']:.0f} s", Result=f"{t_end:.1f} s", Pass="✅" if t_ok else "❌"))
        ok = ok and t_ok
    therm_ok = not over
    rows.append(dict(Objective="Component temperatures within limits",
                     Result=("all within limits" if therm_ok else ", ".join(f"{k} at {v:.0f} s" for k, v in over.items())),
                     Pass="✅" if therm_ok else ("❌" if M.get("thermal_required") else "⚠️")))
    if M.get("thermal_required"):
        ok = ok and therm_ok
    payload = float(p.get("payload", 0.0))
    if M.get("payload_min"):
        pay_ok = payload >= M["payload_min"] - 1e-9
        rows.append(dict(Objective=f"Payload ≥ {M['payload_min']} kg", Result=f"{payload:.2f} kg", Pass="✅" if pay_ok else "❌"))
        ok = ok and pay_ok
    if mission_id == "M6":
        soc_ok = s["soc"] > 0.0
        rows.append(dict(Objective="Battery not depleted", Result=f"SOC {s['soc'] * 100:.1f} %", Pass="✅" if soc_ok else "❌"))
        ok = ok and soc_ok
    # ---------------- scores ----------------
    eff = 0.0
    if E_used > 0 and s["dist"] > 0:
        eff = min(1.0, _energy_ref(p, env, s["dist"]) / E_used)
    land_q = max(0.0, 1.0 - sink / 3.0) if sink == sink else 0.0
    from engine.atmosphere import isa
    T_amb = isa(env.get("elev", 0.0), env.get("dT", 0.0))[0]     # field ambient air temperature
    margins = {}
    for nm, key, lim in (("Battery", "max_Tb", p["T_lim_b"]), ("ESC", "max_Te", p["T_lim_e"]), ("Motor", "max_Tm", p["T_lim_m"])):
        margins[nm] = ((lim + K0) - s[key]) / max((lim + K0) - T_amb, 1.0)
    m_min = max(0.0, min(margins.values()))
    if mission_id == "M1":
        score = 40 + 30 * land_q + 30 * eff
    elif mission_id == "M3":
        score = 30 + 50 * min(1.0, payload / 2.5) + 20 * eff
    elif mission_id == "M4":
        t_fin = rep["ring_times"][-1] if rings_ok and rep["ring_times"] else t_end
        score = 100 * min(1.0, M["t_ref"] / max(t_fin, 1e-6)) - (30 if not therm_ok else 0)
    elif mission_id == "M5":
        score = 50 + 50 * m_min
    elif mission_id == "M6":
        score = 40 + 60 * eff
    else:  # M7
        score = 50 + 30 * max(0.0, 1.0 - (dist_zone or 1e9) / M["zone"]["r"]) + 20 * land_q
    score = max(0.0, score) if ok else 0.0
    # ---------------- analysis ----------------
    led = []
    E_kJ = E_used / 1e3
    if E_used > 0:
        Q_tot = s["Q_b"] + s["Q_e"] + s["Q_m"]
        led.append(f"Chemical energy drawn {E_kJ:.2f} kJ; heat generated in battery/ESC/motor {Q_tot / 1e3:.2f} kJ "
                   f"({100 * Q_tot / E_used:.0f} %); shaft work {s['W_shaft'] / 1e3:.2f} kJ; useful thrust work "
                   f"{s['E_thrust'] / 1e3:.2f} kJ (propeller CV losses {s['E_prop_loss'] / 1e3:.2f} kJ, i.e. slipstream KE).")
        led.append(f"Energy-efficiency ratio vs. an ideal level flight at the best-range speed over the same {s['dist']:.0f} m: {eff:.2f}.")
    led.append("Peak temperatures: " + ", ".join(f"{nm} {s[k] - K0:.0f} °C (limit {lim:.0f} °C)" for nm, k, lim in
                                                 (("battery", "max_Tb", p["T_lim_b"]), ("ESC", "max_Te", p["T_lim_e"]),
                                                  ("motor", "max_Tm", p["T_lim_m"]))) + ".")
    if crashed:
        led.append(f"Crash cause: {s['crash_reason']}. Landings need sink < 3 m/s, bank < 20°, nose not below the horizon.")
    if mission_id == "M5" and not therm_ok:
        led.append("After the cooling failure the heat-transfer conductance hA dropped, so the steady temperature rise "
                   "Q̇_gen/hA became several times larger. Lower throttle reduces Q̇_gen (∝ I² for the battery).")
    if mission_id == "M7":
        led.append(f"With no motor, potential energy pays for drag work: m g Δh ≈ ∫D ds (glide ratio = L/D).")
    return dict(success=ok, score=float(score), rows=rows, analysis=" ".join(led), eff=eff, margins=margins,
                t_end=t_end, E_used=E_used)
