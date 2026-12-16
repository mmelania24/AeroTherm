"""
SCRIPTED AUTOPILOT used for verification only (it is never shown as a player feature).

Purpose
-------
* Prove that each flight mission is achievable with the published aircraft build (mission thresholds are
  taken from these runs, not invented).
* Produce input logs in exactly the browser's format ([step, throttle, elev, ail, rud, flaps, gear, brakes,
  motor, assist]) so that engine/replay.py can be tested without a browser.

The controller is a simple cascaded proportional–integral design:
  heading error  -> bank command  -> aileron
  altitude error -> climb-rate command -> elevator (angle-of-attack command)
  airspeed error -> throttle
with a glide-slope + flare phase for landing.
"""
from __future__ import annotations

import math

from .flight import new_state, step, DT
from .terrain import height


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Autopilot:
    def __init__(self, waypoints, land=None, V_cruise=14.0, throttle_max=1.0, motor=True, flaps_land=True,
                 rotate_V=None):
        self.wps = list(waypoints)
        self.land = land            # dict(x, z_td, psi) touchdown point and runway heading
        self.Vc = V_cruise
        self.tmax = throttle_max
        self.motor = motor
        self.flaps_land = flaps_land
        self.rotate_V = rotate_V
        self.i = 0
        self.ivs = 0.0
        self.iV = 0.0
        self.phase = "takeoff"

    def controls(self, s, out, p):
        V = out.get("V", math.sqrt(s["vx"] ** 2 + s["vy"] ** 2 + s["vz"] ** 2))
        agl = s["y"] - height(s["x"], s["z"])
        c = dict(throttle=0.0, elevator=0.0, aileron=0.0, rudder=0.0, flaps=False, gear=True, brakes=False,
                 motor=self.motor, assist=True)
        Vr = self.rotate_V or 1.25 * p.get("V_stall_est", 8.0)
        if self.phase == "takeoff":
            c["throttle"] = self.tmax
            if s["on_ground"]:
                c["elevator"] = 0.5 if V > Vr else 0.0
                return c
            if agl > 8.0:
                self.phase = "nav"
            tgt_h, tgt_x, tgt_z, tgt_V = 10.0 + agl, None, None, self.Vc
        if self.phase == "nav":
            if self.i >= len(self.wps):
                self.phase = "approach" if self.land else "hold"
            else:
                w = self.wps[self.i]
                if math.hypot(w["x"] - s["x"], w["z"] - s["z"]) < w.get("capture", 25.0):
                    self.i += 1
                    return self.controls(s, out, p)
                tgt_x, tgt_z, tgt_h, tgt_V = w["x"], w["z"], w["h"], w.get("V", self.Vc)
        if self.phase == "hold":
            tgt_x, tgt_z = s["x"] + math.sin(s["psi"]) * 100, s["z"] - math.cos(s["psi"]) * 100
            tgt_h, tgt_V = agl, self.Vc
        if self.phase in ("approach", "flare", "rollout"):
            return self._land(s, out, p, c, V, agl)
        # ---- lateral ----
        if tgt_x is not None:
            psi_t = math.atan2(tgt_x - s["x"], -(tgt_z - s["z"]))
            err = _wrap(psi_t - s["psi"])
            phi_cmd = _clamp(1.6 * err, -0.8, 0.8)
        else:
            phi_cmd = 0.0
        c["aileron"] = _clamp(2.5 * (phi_cmd - s["phi"]) + 0.25 * s["phi"] / p["p_max"], -1, 1)
        if abs(c["aileron"]) < 0.05:
            c["aileron"] = 0.05 if c["aileron"] >= 0 else -0.05
        # ---- vertical ----
        vs_cmd = _clamp(0.35 * (tgt_h - agl), -2.5, 5.0)
        e = vs_cmd - s["vy"]
        self.ivs = _clamp(self.ivs + e * DT, -3, 3)
        c["elevator"] = _clamp(0.25 * e + 0.15 * self.ivs + 0.6 * (1 / math.cos(s["phi"]) - 1), -1, 1)
        # ---- speed ----
        eV = tgt_V - V
        self.iV = _clamp(self.iV + eV * DT, -10, 10)
        c["throttle"] = _clamp(0.35 + 0.12 * eV + 0.04 * self.iV + 0.1 * vs_cmd, 0.0, self.tmax)
        return c

    def _land(self, s, out, p, c, V, agl):
        L = self.land
        psi_r = L["psi"]
        # along-track distance to touchdown (positive before it) and cross-track error
        dx, dz = L["x"] - s["x"], L["z_td"] - s["z"]
        fwd = (math.sin(psi_r), -math.cos(psi_r))
        along = dx * fwd[0] + dz * fwd[1]
        cross = (s["x"] - L["x"]) * math.cos(psi_r) + (s["z"] - L["z_td"]) * math.sin(psi_r)
        c["flaps"] = self.flaps_land and along < 250
        if s["on_ground"]:
            self.phase = "rollout"
        if self.phase == "rollout":
            c.update(throttle=0.0, elevator=0.0, brakes=V < 12, aileron=0.0,
                     rudder=_clamp(-2.0 * _wrap(s["psi"] - psi_r) - 0.05 * cross, -1, 1))
            return c
        psi_t = psi_r + _clamp(-0.012 * cross, -0.8, 0.8) if along > 30 else psi_r
        if along < -50 or (along > 30 and abs(_wrap(psi_r - s["psi"])) > 1.2):
            # not yet lined up: fly to a point on the extended centreline
            a_t = max(along - 120.0, 150.0)
            px, pz = L["x"] - fwd[0] * a_t, L["z_td"] - fwd[1] * a_t
            psi_t = math.atan2(px - s["x"], -(pz - s["z"]))
        err = _wrap(psi_t - s["psi"])
        phi_lim = 0.15 if agl < 6 else 0.5
        phi_cmd = _clamp(1.6 * err, -phi_lim, phi_lim)
        c["aileron"] = _clamp(2.5 * (phi_cmd - s["phi"]) + 0.25 * s["phi"] / p["p_max"], -1, 1)
        if abs(c["aileron"]) < 0.05:
            c["aileron"] = 0.05 if c["aileron"] >= 0 else -0.05
        h_gs = max(along, 0.0) * math.tan(math.radians(L.get("gs_deg", 5.0)))
        if agl < 2.0 or self.phase == "flare":
            self.phase = "flare"
            vs_cmd = -0.4
        else:
            vs_cmd = _clamp(0.4 * (h_gs - agl) - V * math.tan(math.radians(L.get("gs_deg", 5.0))), -3.0, 1.0)
        e = vs_cmd - s["vy"]
        self.ivs = _clamp(self.ivs + e * DT, -3, 3)
        c["elevator"] = _clamp(0.25 * e + 0.15 * self.ivs + 0.6 * (1 / math.cos(s["phi"]) - 1), -1, 1)
        V_app = L.get("V_app", 11.0)
        eV = V_app - V
        self.iV = _clamp(self.iV + eV * DT, -10, 10)
        thr = 0.25 + 0.12 * eV + 0.04 * self.iV + 0.1 * vs_cmd
        c["throttle"] = 0.0 if (self.phase == "flare" or not self.motor) else _clamp(thr, 0.0, self.tmax)
        return c


def fly(p, env, start, autopilot: Autopilot, mission=None, t_max=600.0, launch=None):
    """Run the Python flight model under the autopilot.  Returns (state, inputs_log, n_steps, trace)."""
    from .replay import initial_state, apply_launch
    env = dict(env)
    s = initial_state(p, env, start)
    if start.get("mode") == "air":
        autopilot.phase = "nav"
    if start.get("mode") == "catapult" and launch:
        apply_launch(s, launch["v"], launch.get("theta_deg", 10.0), launch.get("rail_len", 2.5))
        autopilot.phase = "takeoff"
    inputs = []
    last = None
    out = {}
    trace = []
    rings = [dict(r) for r in (mission or {}).get("rings", [])]
    ri = 0
    n = int(t_max / DT)
    i = 0
    for i in range(n):
        c = autopilot.controls(s, out, p)
        q = [round(c["throttle"], 2), round(c["elevator"], 2), round(c["aileron"], 2), round(c["rudder"], 2),
             int(bool(c["flaps"])), int(bool(c["gear"])), int(bool(c["brakes"])), int(bool(c["motor"])), int(bool(c["assist"]))]
        if q != last:
            inputs.append([i] + q)
            last = q
        cq = dict(throttle=q[0], elevator=q[1], aileron=q[2], rudder=q[3], flaps=bool(q[4]), gear=bool(q[5]),
                  brakes=bool(q[6]), motor=bool(q[7]), assist=bool(q[8]))
        cf = env.get("cool_fail")
        if cf and s["t"] >= cf["t"] and env.get("cooling_factor") != cf["factor"]:
            env["cooling_factor"] = cf["factor"]
        out = step(s, cq, p, env, DT)
        if ri < len(rings) and math.dist((s["x"], s["y"], s["z"]), (rings[ri]["x"], rings[ri]["y"], rings[ri]["z"])) < rings[ri]["r"]:
            ri += 1
        if i % 60 == 0:
            trace.append((s["t"], s["x"], s["y"], s["z"], out["V"], s["Tb"] - 273.15, s["Te"] - 273.15, s["Tm"] - 273.15, s["soc"]))
        if s["crashed"] or s["landed"]:
            break
        if mission and mission.get("time_limit") and s["t"] > mission["time_limit"]:
            break
        if mission and rings and ri >= len(rings) and not mission.get("require_landing") and not mission.get("zone"):
            break
    return s, inputs, i + 1, trace, ri
