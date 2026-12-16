"""
EDUCATIONAL FLIGHT MODEL  (point-mass translational dynamics + rate-commanded attitude kinematics)
coupled to the electric drivetrain and the lumped thermal models.

THIS FILE IS MIRRORED LINE-BY-LINE IN components/flight/physics.js.  The browser runs the JS copy at a
fixed 120 Hz step for real-time play; after the flight the recorded control inputs are replayed here
(the authoritative Python model) and the two trajectories are compared on the Validation page.

Simplifications (documented in docs/THERMODYNAMIC_MODEL.md):
  * translational motion: Newton's 2nd law for the centre of mass, forces = lift + drag + side force
    + thrust + weight (+ ground reaction/friction on the ground), still air
  * attitude: NOT a full 6-DOF moment model.  The elevator commands an angle of attack, the ailerons a
    roll rate, the rudder a yaw rate; control power scales with dynamic pressure (V/V_ctrl)^2 and the
    aircraft weathervanes into sideslip.  Bank limited to 75 deg, pitch to 80 deg (no aerobatics).
  * aerodynamics: linear lift curve with a stall break, parabolic drag polar, flaps add C_L and C_D
  * integrator: semi-implicit (symplectic) Euler, dt = 1/120 s; thermal states explicit Euler (dt << tau)
"""
from __future__ import annotations

import math

from .atmosphere import isa
from .constants import G0
from .electric import ocv_cell, hA_eff
from .propeller import thrust_from_power
from .terrain import height, on_runway

DT = 1.0 / 120.0
ALPHA_TRIM = 0.04          # rad, angle of attack commanded with the stick centred
CY_BETA = 0.6              # side-force coefficient per rad of sideslip
BANK_MAX = 1.3             # rad (~75 deg)
PITCH_MAX = 1.4            # rad (~80 deg)
CRASH_SINK = 3.0           # m/s maximum vertical speed at touchdown
SAFE_SINK = 1.5            # m/s "good landing" threshold


def new_state(p: dict, env: dict, x=0.0, z=-10.0, psi=0.0, y=None, V0=0.0, airborne=False):
    """Initial state.  Default: on the runway threshold facing north, at rest."""
    hg = height(x, z)
    y = hg + p["gear_h"] if y is None else y
    fx, fz = math.sin(psi), -math.cos(psi)
    T0 = env.get("T_ground", isa(env.get("elev", 0.0), env.get("dT", 0.0))[0])
    return dict(t=0.0, x=x, y=y, z=z, vx=V0 * fx, vy=0.0, vz=V0 * fz, psi=psi, th=0.0, phi=0.0,
                soc=env.get("soc0", 1.0), Tb=T0, Te=T0, Tm=T0, Tb0=T0, Te0=T0, Tm0=T0,
                on_ground=not airborne, crashed=False, crash_reason="", landed=False, esc_cut=False,
                touch_sink=0.0, touch_speed=0.0, touch_x=0.0, touch_z=0.0, touch_runway=False, n_touch=0,
                E_chem=0.0, Q_b=0.0, Q_e=0.0, Q_m=0.0, W_shaft=0.0, E_thrust=0.0, E_prop_loss=0.0,
                Qout_b=0.0, Qout_e=0.0, Qout_m=0.0, W_drag=0.0, W_grav=0.0, W_fric=0.0, W_aero_other=0.0,
                dist=0.0, max_Tb=T0, max_Te=T0, max_Tm=T0)


def step(s: dict, c: dict, p: dict, env: dict, dt: float = DT) -> dict:
    """Advance the state s by dt under controls c.  Returns an outputs dict (instruments)."""
    out = {}
    # ---------- atmosphere ----------
    T_amb, P_amb, rho = isa(env.get("elev", 0.0) + max(s["y"], -400.0), env.get("dT", 0.0))
    m = p["mass"]
    # ---------- body axes ----------
    cps, sps = math.cos(s["psi"]), math.sin(s["psi"])
    cth, sth = math.cos(s["th"]), math.sin(s["th"])
    cph, sph = math.cos(s["phi"]), math.sin(s["phi"])
    fx, fy, fz = sps * cth, sth, -cps * cth
    r0x, r0y, r0z = cps, 0.0, sps
    u0x, u0y, u0z = r0y * fz - r0z * fy, r0z * fx - r0x * fz, r0x * fy - r0y * fx
    rx, ry, rz = r0x * cph - u0x * sph, r0y * cph - u0y * sph, r0z * cph - u0z * sph
    ux, uy, uz = u0x * cph + r0x * sph, u0y * cph + r0y * sph, u0z * cph + r0z * sph
    vx, vy, vz = s["vx"], s["vy"], s["vz"]
    V = math.sqrt(vx * vx + vy * vy + vz * vz)
    vf = vx * fx + vy * fy + vz * fz
    vu = vx * ux + vy * uy + vz * uz
    vr = vx * rx + vy * ry + vz * rz
    if V > 0.5:
        alpha = math.atan2(-vu, vf)
        beta = math.asin(max(-1.0, min(1.0, vr / V)))
        vhx, vhy, vhz = vx / V, vy / V, vz / V
    else:
        alpha = 0.0; beta = 0.0; vhx, vhy, vhz = fx, fy, fz
    qd = 0.5 * rho * V * V
    # ---------- aerodynamics ----------
    flaps = 1.0 if c.get("flaps") else 0.0
    CL0 = p["CL0"] + flaps * p["flap_dCL"]
    CLmax = p["CLmax"] + flaps * p["flap_dCL"] * 0.8
    a_s = (CLmax - CL0) / p["CLa"]
    if alpha <= a_s:
        CL = max(CL0 + p["CLa"] * alpha, -0.8)
        stalled = False
    else:
        CL = max(CLmax - 2.0 * (alpha - a_s), 0.35 * CLmax)
        stalled = True
    gear_down = (not p["retract"]) or c.get("gear", True)
    CD0 = p["CD0"] + (p["CD0_gear_down"] if gear_down else p["CD0_gear_up"]) + flaps * p["flap_dCD"]
    CD = CD0 + CL * CL / (math.pi * p["e"] * p["AR"]) + (1.0 * (alpha - a_s) if stalled else 0.0)
    L = qd * p["S"] * CL
    D = qd * p["S"] * CD
    Y = -CY_BETA * qd * p["S"] * beta
    # lift direction: component of body-up perpendicular to the velocity
    ud = ux * vhx + uy * vhy + uz * vhz
    lx, ly, lz = ux - ud * vhx, uy - ud * vhy, uz - ud * vhz
    ln = math.sqrt(lx * lx + ly * ly + lz * lz)
    if ln > 1e-9:
        lx, ly, lz = lx / ln, ly / ln, lz / ln
    # ---------- propulsion: battery -> ESC -> motor -> propeller ----------
    tau = max(0.0, min(1.0, c.get("throttle", 0.0)))
    if (not c.get("motor", True)) or s["soc"] <= 0.0 or s["crashed"]:
        tau = 0.0
    if s["esc_cut"]:
        tau = min(tau, 0.5)
    P_cmd = tau * p["P_shaft_max"]
    Vo = p["Ns"] * ocv_cell(s["soc"])
    Rp = p["Ns"] * p["R_cell"] / p["Np"]
    P_min = P_cmd / p["eta_m"]
    P_t = P_min / p["eta_esc"]
    limited = False
    if P_t > 0.0:
        disc = Vo * Vo - 4.0 * Rp * P_t
        if disc < 0.0:
            I = Vo / (2.0 * Rp); P_t = Vo * I - I * I * Rp; P_min = P_t * p["eta_esc"]; limited = True
        else:
            I = (Vo - math.sqrt(disc)) / (2.0 * Rp)
    else:
        I = 0.0; P_t = 0.0; P_min = 0.0
    P_shaft = P_min * p["eta_m"]
    Q_batt = I * I * Rp
    Q_esc = P_t * (1.0 - p["eta_esc"])
    Q_mot = P_min * (1.0 - p["eta_m"])
    P_chem = Vo * I
    Vax = max(vf, 0.0)
    A_disk = math.pi * p["D_prop"] * p["D_prop"] / 4.0
    T = thrust_from_power(p["eta_prof"] * P_shaft, Vax, rho, A_disk)
    vi = (-0.5 * Vax + math.sqrt(0.25 * Vax * Vax + T / (2.0 * rho * A_disk))) if T > 0 else 0.0
    # ---------- lumped thermal models (component-average temperatures) ----------
    cf = env.get("cooling_factor", 1.0)
    hb = hA_eff(p["hA0_b"], p["hA1_b"] * cf, p["cool_frac"] * V)
    he = hA_eff(p["hA0_e"], p["hA1_e"] * cf, p["cool_frac"] * V)
    hm = hA_eff(p["hA0_m"], p["hA1_m"] * cf, Vax + 2.0 * vi)
    qob = hb * (s["Tb"] - T_amb); qoe = he * (s["Te"] - T_amb); qom = hm * (s["Tm"] - T_amb)
    s["Tb"] += dt * (Q_batt - qob) / p["mc_batt"]
    s["Te"] += dt * (Q_esc - qoe) / p["mc_esc"]
    s["Tm"] += dt * (Q_mot - qom) / p["mc_mot"]
    if s["Te"] > p["T_lim_e"] + 273.15:
        s["esc_cut"] = True          # ESC thermal protection: power limited to 50 %
    elif s["Te"] < p["T_lim_e"] + 263.15:
        s["esc_cut"] = False
    s["soc"] = max(0.0, s["soc"] - I * dt / (3600.0 * p["Np"] * p["C_cell"]))
    # ---------- forces ----------
    Fx = L * lx - D * vhx + Y * rx + T * fx
    Fy = L * ly - D * vhy + Y * ry + T * fy - m * G0
    Fz = L * lz - D * vhz + Y * rz + T * fz
    # ---------- attitude kinematics ----------
    eff = min(1.0, (V / p["V_ctrl"]) ** 2)
    elev = max(-1.0, min(1.0, c.get("elevator", 0.0)))
    ail = max(-1.0, min(1.0, c.get("aileron", 0.0)))
    rud = max(-1.0, min(1.0, c.get("rudder", 0.0)))
    a_cmd = ALPHA_TRIM + elev * p["alpha_cmd_max"]
    qb = p["k_alpha"] * eff * (a_cmd - alpha)
    level_gain = 1.5 if (c.get("assist", True) and abs(ail) < 0.05) else 0.25
    pb = ail * p["p_max"] * eff - level_gain * s["phi"] * eff
    rb = rud * p["r_max"] * eff + p["k_beta"] * beta * eff
    s["phi"] += dt * (pb + (qb * sph + rb * cph) * math.tan(s["th"]))
    s["th"] += dt * (qb * cph - rb * sph)
    s["psi"] += dt * (qb * sph + rb * cph) / cth
    s["phi"] = max(-BANK_MAX, min(BANK_MAX, s["phi"]))
    s["th"] = max(-PITCH_MAX, min(PITCH_MAX, s["th"]))
    # ---------- translational integration (semi-implicit Euler) ----------
    ax_, ay_, az_ = Fx / m, Fy / m, Fz / m
    vx += ax_ * dt; vy += ay_ * dt; vz += az_ * dt
    # energy bookkeeping (power of each force on the updated velocity)
    s["W_drag"] += -D * (vhx * vx + vhy * vy + vhz * vz) * dt
    s["W_grav"] += -m * G0 * vy * dt
    s["W_aero_other"] += (L * (lx * vx + ly * vy + lz * vz) + Y * (rx * vx + ry * vy + rz * vz)) * dt
    x = s["x"] + vx * dt; y = s["y"] + vy * dt; z = s["z"] + vz * dt
    # ---------- ground contact ----------
    hg = height(x, z)
    if y - hg <= p["gear_h"] and not s["crashed"]:
        if not s["on_ground"]:
            sink = -vy
            s["n_touch"] += 1
            s["touch_sink"] = sink; s["touch_speed"] = math.sqrt(vx * vx + vz * vz)
            s["touch_x"] = x; s["touch_z"] = z; s["touch_runway"] = on_runway(x, z)
            reason = ""
            if hg < 0.0:
                reason = "Ditched in the lake"
            elif sink > CRASH_SINK:
                reason = f"Hard impact: sink rate {sink:.1f} m/s > {CRASH_SINK:.0f} m/s"
            elif abs(s["phi"]) > 0.35:
                reason = "Wing strike: bank angle too large at touchdown"
            elif s["th"] < -0.15:
                reason = "Nose-first impact"
            elif p["retract"] and not gear_down:
                reason = "Gear-up landing"
            if reason:
                s["crashed"] = True; s["crash_reason"] = reason
        s["on_ground"] = True
        y = hg + p["gear_h"]
        vy = max(vy, 0.0) if not s["crashed"] else 0.0
        # wheels: no sideslip, steering by rudder, rolling / braking / skid friction
        hx, hz = math.sin(s["psi"]), -math.cos(s["psi"])
        vh = vx * hx + vz * hz
        vx, vz = vh * hx, vh * hz
        if p["skid"]:
            mu = p["mu_skid"]
        else:
            mu = p["mu_brake"] if c.get("brakes") else p["mu_roll"]
        N = max(m * G0 - L * ly - T * fy, 0.0)
        dv = mu * N / m * dt
        spd = abs(vh)
        if s["crashed"]:
            vx *= 0.9; vz *= 0.9
        elif spd > 1e-9:
            k = max(0.0, spd - dv) / spd
            s["W_fric"] -= mu * N * spd * dt if dv < spd else 0.5 * m * spd * spd
            vx *= k; vz *= k
        s["psi"] += dt * rud * 1.2 * min(spd, 8.0) / 8.0
        s["phi"] *= max(0.0, 1.0 - 8.0 * dt)
        s["th"] = max(0.0, min(0.22, s["th"]))
    else:
        if s["on_ground"] and y - hg > p["gear_h"] + 0.02:
            s["on_ground"] = False
    s["landed"] = s["on_ground"] and not s["crashed"] and s["n_touch"] > 0 and math.hypot(vx, vz) < 0.5
    s["dist"] += math.sqrt(vx * vx + vz * vz) * dt
    s["x"], s["y"], s["z"], s["vx"], s["vy"], s["vz"] = x, y, z, vx, vy, vz
    # ---------- cumulative energy ledger ----------
    s["E_chem"] += P_chem * dt; s["Q_b"] += Q_batt * dt; s["Q_e"] += Q_esc * dt; s["Q_m"] += Q_mot * dt
    s["W_shaft"] += P_shaft * dt; s["E_thrust"] += T * Vax * dt; s["E_prop_loss"] += (P_shaft - T * Vax) * dt
    s["Qout_b"] += qob * dt; s["Qout_e"] += qoe * dt; s["Qout_m"] += qom * dt
    s["max_Tb"] = max(s["max_Tb"], s["Tb"]); s["max_Te"] = max(s["max_Te"], s["Te"]); s["max_Tm"] = max(s["max_Tm"], s["Tm"])
    s["t"] += dt
    out.update(V=V, alpha=alpha, beta=beta, CL=CL, CD=CD, L=L, D=D, T=T, v_i=vi, rho=rho, T_amb=T_amb,
               P_amb=P_amb, stalled=stalled, I=I, V_oc=Vo, V_t=Vo - I * Rp, P_chem=P_chem, P_t=P_t,
               P_shaft=P_shaft, Q_batt=Q_batt, Q_esc=Q_esc, Q_mot=Q_mot, qob=qob, qoe=qoe, qom=qom,
               hb=hb, he=he, hm=hm, limited=limited, tau=tau, vs=vy, agl=y - hg, Vax=Vax)
    return out
