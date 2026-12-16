"""
PNEUMATIC CATAPULT (launch stroke) — connects the charged storage tank to the aircraft.

    [ TANK  m_t, T_t, P_t ] --launch valve (orifice, CdA)--> [ CYLINDER m_c, T_c, P_c | piston -> shuttle + aircraft ]

Control volumes and assumptions
  * Tank: rigid, uniform state, ADIABATIC during the stroke (stroke time ~0.1-0.3 s << wall
    thermal time constant m cv / hA ~ minutes), mass leaves at the tank state.
        dm_t/dt = -m_dot,   d(m_t cv T_t)/dt = -m_dot cp T_t
  * Launch valve: isentropic nozzle to the throat (choked or unchoked), adiabatic, no work.
    The jet's kinetic energy is dissipated inside the cylinder, so stagnation enthalpy cp T_t enters.
  * Cylinder: open system with a MOVING BOUNDARY (AME 310 "transient piston-cylinder fed by a line"),
    uniform state, adiabatic:
        dm_c/dt = m_dot,    d(m_c cv T_c)/dt = m_dot cp T_t - P_c A v        (W_b rate = P_c A v, OUT)
  * Piston + shuttle + aircraft (Newton's 2nd law):
        M dv/dt = (P_c - P_amb) A - F_fric - M g sin(theta)
  The stroke ends when x = L; the aircraft is released at v_launch.

Energy check (the gas in tank + cylinder is a CONTROL MASS, Q = 0):
        (U_t + U_c)_final - (U_t + U_c)_initial = -W_b,   W_b = INT P_c A v dt
        W_b = P_amb dV  +  KE  +  friction work  +  delta PE        (piston energy balance)
Second-law check (extension): S_gen = delta S_gas >= 0 and useful work <= initial stored exergy.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np
from scipy.integrate import solve_ivp, cumulative_trapezoid

from .constants import CP_AIR, CV_AIR, R_AIR, G0
from .valves import orifice_mass_flow
from .properties import nonflow_exergy, s as s_air
from .solver_guard import budgeted

# Hard cap on right-hand-side evaluations per launch solve (see solver_guard.py). Measured normal use: see
# docs/INCIDENT_MEMORY.md; the cap only stops runaway (pathologically stiff) cases.
LAUNCH_MAX_EVALS = 100_000
V_STOP = 1e-4                  # m/s: below this (while decelerating) the shuttle is taken to have stopped


@dataclass
class LaunchConfig:
    V_tank: float = 0.005        # m^3
    P_tank: float = 800_000.0    # Pa (absolute) tank pressure at launch
    T_tank: float = 298.15       # K
    P_amb: float = 101_325.0
    T_amb: float = 298.15
    bore: float = 0.032          # m  cylinder bore
    stroke: float = 2.5          # m  stroke length (= launch rail length)
    V_dead: float = 2.0e-5       # m^3 cylinder dead volume at x = 0
    CdA_valve: float = 5.0e-5    # m^2 effective launch-valve area
    m_aircraft: float = 2.5      # kg
    m_shuttle: float = 0.4       # kg
    F_fric: float = 15.0         # N  Coulomb friction on the shuttle
    theta_deg: float = 10.0      # rail inclination
    rtol: float = 1e-9

    @property
    def area(self):
        return np.pi * self.bore ** 2 / 4.0


@dataclass
class LaunchResult:
    ok: bool
    v_launch: float
    t_stroke: float
    data: dict
    summary: dict
    message: str


def _peak_accel(t, v):
    """Peak acceleration in g from the velocity history (duplicate event-time samples removed first)."""
    keep = np.concatenate([[True], np.diff(t) > 0])
    t, v = t[keep], v[keep]
    return float(np.max(np.gradient(v, t)) / G0) if t.size > 2 else 0.0


def simulate_launch(cfg: LaunchConfig) -> LaunchResult:
    for nm in ("V_tank", "P_tank", "T_tank", "bore", "stroke", "V_dead", "CdA_valve", "m_aircraft"):
        if getattr(cfg, nm) <= 0:
            raise ValueError(f"{nm} must be positive.")
    if cfg.CdA_valve > 1e-3:
        raise ValueError("Launch-valve effective area must be <= 1e-3 m^2 (larger valves make the model too stiff).")
    if cfg.P_tank <= cfg.P_amb:
        return LaunchResult(False, 0.0, 0.0, {}, {}, "Tank pressure is not above ambient: the catapult cannot move.")
    A = cfg.area; M = cfg.m_aircraft + cfg.m_shuttle; th = np.radians(cfg.theta_deg)
    mt0 = cfg.P_tank * cfg.V_tank / (R_AIR * cfg.T_tank)
    mc0 = cfg.P_amb * cfg.V_dead / (R_AIR * cfg.T_amb)
    y0 = [mt0, cfg.T_tank, mc0, cfg.T_amb, 0.0, 0.0]

    def flows(y):
        mt, Tt, mc, Tc, x, v = y
        Pt = mt * R_AIR * Tt / cfg.V_tank
        Vc = cfg.V_dead + A * x
        Pc = mc * R_AIR * Tc / Vc
        if Pt >= Pc:
            md = float(orifice_mass_flow(Pt, Tt, Pc, cfg.CdA_valve)); h_up = CP_AIR * Tt
        else:
            md = -float(orifice_mass_flow(Pc, Tc, Pt, cfg.CdA_valve)); h_up = CP_AIR * Tc
        return Pt, Pc, Vc, md, h_up

    def f(t, y):
        mt, Tt, mc, Tc, x, v = y
        Pt, Pc, Vc, md, h_up = flows(y)
        dmt = -md
        dTt = (-md * h_up - CV_AIR * Tt * dmt) / (mt * CV_AIR) if md > 0 else (-md * h_up - CV_AIR * Tt * dmt) / (mt * CV_AIR)
        dmc = md
        Wb = Pc * A * v
        dTc = (md * h_up - Wb - CV_AIR * Tc * dmc) / (mc * CV_AIR)
        Fnet = (Pc - cfg.P_amb) * A - M * G0 * np.sin(th)
        if v > 1e-9:
            Fnet -= cfg.F_fric
        elif Fnet > cfg.F_fric:
            Fnet -= cfg.F_fric
        else:
            Fnet = 0.0          # static friction holds the shuttle
        return [dmt, dTt, dmc, dTc, v, Fnet / M]

    def ev_end(t, y):
        return y[4] - cfg.stroke
    ev_end.terminal = True; ev_end.direction = 1

    # The shuttle has stopped mid-stroke (friction now exceeds the gas force). Integrating on would chatter at the
    # stick/slip switch of the Coulomb-friction model and never advance, which once grew a process past 40 GB (see
    # docs/INCIDENT_MEMORY.md). Modelling assumption: a shuttle that comes to rest before the end of the stroke is
    # a failed launch; no restart is modelled.
    def ev_stop(t, y):
        return y[5] - V_STOP
    ev_stop.terminal = True; ev_stop.direction = -1

    sol = solve_ivp(budgeted(f, LAUNCH_MAX_EVALS, "Catapult launch"), (0.0, 5.0), y0, method="LSODA", rtol=cfg.rtol, atol=[1e-12, 1e-8, 1e-12, 1e-8, 1e-10, 1e-10],
                    events=[ev_end, ev_stop], dense_output=True, max_step=2e-3)
    if not sol.success:
        raise RuntimeError(sol.message)
    reached = sol.status == 1 and sol.t_events[0].size > 0
    stopped = sol.status == 1 and sol.t_events[1].size > 0
    t_end = sol.t[-1]
    t = np.linspace(0, t_end, 600)
    Y = sol.sol(t)
    mt, Tt, mc, Tc, x, v = Y
    Pt = mt * R_AIR * Tt / cfg.V_tank
    Vc = cfg.V_dead + A * x
    Pc = mc * R_AIR * Tc / Vc
    Wb = cumulative_trapezoid(Pc * A * v, t, initial=0.0)
    W_atm = cumulative_trapezoid(cfg.P_amb * A * v, t, initial=0.0)
    W_fric = cumulative_trapezoid(np.where(v > 1e-9, cfg.F_fric * v, 0.0), t, initial=0.0)
    KE = 0.5 * M * v ** 2
    PE = M * G0 * np.sin(th) * x
    U = mt * CV_AIR * Tt + mc * CV_AIR * Tc
    energy_res = (U - U[0]) + Wb                      # control-mass first law (Q = 0)
    piston_res = Wb - (W_atm + W_fric + KE + PE)      # piston/shuttle mechanical energy balance
    S = mt * s_air(Tt, Pt) + mc * s_air(Tc, Pc)
    Phi = mt * nonflow_exergy(Tt, Pt, cfg.T_amb, cfg.P_amb) + mc * nonflow_exergy(Tc, Pc, cfg.T_amb, cfg.P_amb)
    useful = Wb - W_atm
    v_launch = float(v[-1]) if reached else 0.0
    KE_ac = 0.5 * cfg.m_aircraft * v_launch ** 2
    summary = dict(
        v_launch=v_launch, t_stroke=float(t_end), W_b=float(Wb[-1]), W_atm=float(W_atm[-1]), W_fric=float(W_fric[-1]),
        KE_total=float(KE[-1]), KE_aircraft=KE_ac, PE=float(PE[-1]), W_useful=float(useful[-1]),
        U_initial=float(U[0]), U_final=float(U[-1]), Phi_initial=float(Phi[0]), Phi_final=float(Phi[-1]),
        S_gen=float(S[-1] - S[0]), P_tank_final=float(Pt[-1]), T_tank_final=float(Tt[-1]),
        energy_res_rel=float(np.max(np.abs(energy_res)) / max(abs(Wb[-1]), 1e-9)),
        piston_res_rel=float(np.max(np.abs(piston_res)) / max(abs(Wb[-1]), 1e-9)),
        mass_res_rel=float(np.max(np.abs((mt + mc) - (mt[0] + mc[0]))) / (mt[0] + mc[0])),
        eta_launch_energy=KE_ac / max(Phi[0], 1e-9),   # aircraft KE / initial stored exergy
        peak_accel_g=_peak_accel(t, v),
    )
    data = dict(t=t, P_tank=Pt, T_tank=Tt, P_cyl=Pc, T_cyl=Tc, x=x, v=v, W_b=Wb, KE=KE,
                U=U, Phi=Phi, energy_res=energy_res, piston_res=piston_res)
    if reached:
        msg = f"Aircraft released at {v_launch:.1f} m/s after {t_end * 1000:.0f} ms"
    elif stopped:
        msg = (f"Shuttle stopped after {float(x[-1]):.2f} m of the {cfg.stroke:.2f} m stroke: the expanding gas could no "
               "longer overcome friction (and the rail incline). Launch failed: charge the tank higher or reduce the load.")
    else:
        msg = "Shuttle stalled before the end of the stroke: insufficient tank pressure."
    return LaunchResult(reached, v_launch, float(t_end), data, summary, msg)
