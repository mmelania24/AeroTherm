"""
INTEGRATED CATEGORY 6 SYSTEM:  compressor (SSSF) -> aftercooler (SSSF) -> rigid storage tank (transient)
                                                                       -> vent / launch valve (depletion)

     ambient air (1)        (2)            (3)                    tank (uniform state)
  P_in, T_in ---> [COMPRESSOR] ---> [AFTERCOOLER] ---> check valve ---> [ TANK  m, T, P ] ---> vent orifice ---> ambient
                  W_dot < 0          Q_ac < 0                           Q_wall, Q_ext            m_dot_e
                  (SSSF CV)          (SSSF CV)                          (TRANSIENT CV)

TANK CONTROL VOLUME (rigid, uniform state, Borgnakke Eq. 4.x / AME 310 cheat sheet B, rate form):
    mass:    dm/dt = m_dot_i - m_dot_e
    energy:  dU/dt = Q_dot - W_dot + m_dot_i h_i - m_dot_e h_e
             with U = m Cv T,  h_i = Cp T_3 (line state),  h_e = Cp T (tank state),  W_dot = 0 (rigid)
    =>       m Cv dT/dt = Q_dot + m_dot_i (Cp T_3 - Cv T) - m_dot_e (Cp T - Cv T)
                        = Q_dot + m_dot_i (Cp T_3 - Cv T) - m_dot_e R T
    Q_dot = -hA (T - T_amb)  [wall convection]  +  Q_ext  [user heater (+) / cooler (-)]
    P = m R T / V

The SSSF devices are evaluated at every instant with P_2 = P_tank + dP_line (quasi-steady).
NUMERICS: scipy solve_ivp (DOP853, rtol 1e-10) with event location for the cut-off pressure,
plus an independent fixed-step RK4 (rk4_fill) used for convergence studies.
BALANCES: all cumulative integrals (heat, work, enthalpy in/out, mass in/out) are computed by
POST-PROCESSING the saved trajectory with the trapezoid rule — they are NOT extra ODE states,
so the residuals are an independent check of the solution.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, field

import numpy as np
from scipy.integrate import solve_ivp, cumulative_trapezoid

from .constants import CP_AIR, CV_AIR, R_AIR, K_AIR
from .solver_guard import budgeted, SolverWorkLimit

# Hard caps per fill (shared by all segments; see solver_guard.py). They stop only runaway cases.
FILL_MAX_EVALS = 2_000_000
FILL_MAX_SEGMENTS = 50
FILL_ATOL = (1e-14, 1e-9)     # absolute tolerances: mass [kg], temperature [K]
# Physical-validity floor: below this the external cooler has removed more energy than the gas holds and the
# ideal-gas model is meaningless (air liquefies near 80 K). The run stops with a warning instead of reporting
# negative temperatures and pressures.
T_FLOOR = 100.0                # K
from .compressor import compressor_T2_vec, volumetric_efficiency
from .valves import orifice_mass_flow
from .properties import nonflow_exergy, flow_exergy, s as s_air


# ---------------------------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------------------------
@dataclass
class FillConfig:
    # surroundings (dead state for exergy)
    P_amb: float = 101_325.0      # Pa
    T_amb: float = 298.15         # K
    # compressor inlet (state 1)
    P_in: float = 101_325.0       # Pa
    T_in: float = 298.15          # K
    # compressor
    m_dot_rated: float = 1.0e-3   # kg/s delivered at r = 1 (positive-displacement)
    eta_s: float = 0.75           # isentropic efficiency (extension beyond AME 310)
    clearance: float = 0.0        # clearance fraction c for volumetric efficiency (0 = ideal PD)
    eta_motor: float = 0.85       # electric motor efficiency driving the compressor
    dP_line: float = 0.0          # Pa  line/check-valve pressure drop between compressor and tank
    T2_limit: float = 473.15      # K   compressor discharge temperature limit (operating limit)
    # aftercooler
    eps_ac: float = 0.70          # effectiveness 0..1 (cold side = ambient air)
    # tank
    V_tank: float = 0.005         # m^3
    P0_tank: float = 101_325.0    # Pa  initial absolute pressure
    T0_tank: float = 298.15       # K   initial temperature
    hA: float = 1.5               # W/K wall heat-transfer conductance (0 = insulated)
    Q_ext: float = 0.0            # W   external heater (+) / cooler (-) applied to tank gas
    P_tank_limit: float = 1_200_000.0  # Pa tank rated pressure (operating limit)
    # control
    t_fill_max: float = 120.0     # s   compressor runs at most this long
    P_cutoff: float | None = 800_000.0  # Pa  pressure switch stops the compressor (None = no switch)
    t_end: float = 180.0          # s   total simulated time (fill + hold)
    CdA_vent: float = 0.0         # m^2 effective vent orifice area (0 = closed)
    t_vent_open: float | None = None  # s  vent opens at this time (None = never)
    # numerics
    rtol: float = 1e-10
    n_out: int = 1200             # output samples (approx.)
    method: str = "DOP853"        # explicit 8th-order RK; use "Radau" (implicit) for stiff cases (very large hA)

    def validate(self) -> list[str]:
        """Raise ValueError for physically invalid inputs, return a list of warnings."""
        errs, warns = [], []
        for name in ("P_amb", "T_amb", "P_in", "T_in", "V_tank", "P0_tank", "T0_tank"):
            v = getattr(self, name)
            if not np.isfinite(v) or v <= 0:
                errs.append(f"{name} must be positive and finite (absolute units).")
        if not (0 < self.eta_s <= 1):
            errs.append("Compressor isentropic efficiency must be in (0, 1].")
        if not (0 < self.eta_motor <= 1):
            errs.append("Motor efficiency must be in (0, 1].")
        if not (0 <= self.eps_ac <= 1):
            errs.append("Aftercooler effectiveness must be in [0, 1].")
        if self.m_dot_rated < 0:
            errs.append("Mass flow rate cannot be negative.")
        if self.hA < 0:
            errs.append("hA cannot be negative.")
        if self.clearance < 0 or self.clearance > 0.5:
            errs.append("Clearance fraction must be between 0 and 0.5.")
        if self.t_end <= 0:
            errs.append("Simulation time must be positive.")
        if self.dP_line < 0:
            errs.append("Line pressure drop cannot be negative.")
        if errs:
            raise ValueError(" ".join(errs))
        if self.P0_tank < self.P_in:
            warns.append("Initial tank pressure is below the compressor inlet pressure: at first the "
                         "compressor does no compression (pressure ratio clamped to 1).")
        if self.P_cutoff is not None and self.P_cutoff <= self.P0_tank:
            warns.append("Cut-off pressure is not above the initial tank pressure: the compressor will not run.")
        return warns

    def as_dict(self):
        return asdict(self)


# ---------------------------------------------------------------------------------------------
# instantaneous device model (shared by every integrator and by post-processing)
# ---------------------------------------------------------------------------------------------
def devices(cfg: FillConfig, m, T, comp_on, vent_open):
    """Evaluate SSSF devices + tank fluxes for given tank state(s).  Vectorised over m, T."""
    m = np.asarray(m, float); T = np.asarray(T, float)
    P = m * R_AIR * T / cfg.V_tank
    P2 = P + cfg.dP_line
    r = np.maximum(P2 / cfg.P_in, 1.0)
    on = np.asarray(comp_on, float) * np.ones_like(m)
    m_in = on * cfg.m_dot_rated * volumetric_efficiency(r, cfg.clearance)
    T2 = compressor_T2_vec(cfg.T_in, r, cfg.eta_s)
    T3 = T2 - cfg.eps_ac * (T2 - cfg.T_amb)
    W_comp = m_in * CP_AIR * (cfg.T_in - T2)          # W, course sign (negative = in)
    Q_ac = m_in * CP_AIR * (T3 - T2)                   # W, negative = removed from air
    W_elec = -W_comp / cfg.eta_motor                   # W electrical input magnitude (>= 0)
    Q_wall = -cfg.hA * (T - cfg.T_amb)                 # W into tank gas
    vo = np.asarray(vent_open, float) * np.ones_like(m)
    m_out = vo * np.maximum(orifice_mass_flow(P, T, cfg.P_amb, cfg.CdA_vent) if cfg.CdA_vent > 0 else 0.0 * P, 0.0)
    Q_tot = Q_wall + cfg.Q_ext
    return dict(P=P, P2=P2, r=r, m_in=m_in, T2=T2, T3=T3, W_comp=W_comp, Q_ac=Q_ac,
                W_elec=W_elec, Q_wall=Q_wall, Q_ext=cfg.Q_ext * np.ones_like(m), m_out=m_out, Q_tot=Q_tot)


def rhs(cfg: FillConfig, m, T, comp_on, vent_open):
    """Tank mass and energy balances -> (dm/dt, dT/dt)."""
    d = devices(cfg, m, T, comp_on, vent_open)
    dm = d["m_in"] - d["m_out"]
    dT = (d["Q_tot"] + d["m_in"] * (CP_AIR * d["T3"] - CV_AIR * T) - d["m_out"] * R_AIR * T) / (m * CV_AIR)
    return dm, dT


# ---------------------------------------------------------------------------------------------
# main simulation
# ---------------------------------------------------------------------------------------------
@dataclass
class FillResult:
    cfg: dict
    t: np.ndarray
    data: dict                 # time series (SI)
    summary: dict              # scalar results (SI)
    events: list = field(default_factory=list)
    warnings: list = field(default_factory=list)


def simulate_fill(cfg: FillConfig) -> FillResult:
    warns = cfg.validate()
    m0 = cfg.P0_tank * cfg.V_tank / (R_AIR * cfg.T0_tank)
    y = np.array([m0, cfg.T0_tank])
    t = 0.0
    comp_on = cfg.t_fill_max > 0 and cfg.m_dot_rated > 0 and (cfg.P_cutoff is None or cfg.P_cutoff > cfg.P0_tank)
    vent_open = cfg.t_vent_open is not None and cfg.t_vent_open <= 0 and cfg.CdA_vent > 0
    events_log = []
    if not comp_on and cfg.P_cutoff is not None and cfg.P_cutoff <= cfg.P0_tank:
        events_log.append((0.0, "Compressor did not start (tank already at cut-off pressure)"))

    T_list, M_list, Tm_list, ON_list, VO_list = [], [], [], [], []
    dt_out = cfg.t_end / cfg.n_out
    t_cut = None

    n_evals = [0]; n_seg = 0
    while t < cfg.t_end - 1e-12:
        n_seg += 1
        if n_seg > FILL_MAX_SEGMENTS:
            raise SolverWorkLimit("Tank fill: too many solver segments (state changes); the run was stopped.")
        # next scheduled breakpoint
        bps = [cfg.t_end]
        if comp_on and cfg.t_fill_max > t:
            bps.append(cfg.t_fill_max)
        if cfg.t_vent_open is not None and cfg.t_vent_open > t and cfg.CdA_vent > 0:
            bps.append(cfg.t_vent_open)
        t_next = min(bps)

        def f(tt, yy, _on=comp_on, _vo=vent_open):
            dm, dT = rhs(cfg, yy[0], yy[1], _on, _vo)
            return [float(dm), float(dT)]

        evs = []
        if comp_on and cfg.P_cutoff is not None:
            def ev_cut(tt, yy):
                return yy[0] * R_AIR * yy[1] / cfg.V_tank - cfg.P_cutoff
            ev_cut.terminal = True; ev_cut.direction = 1
            evs.append(ev_cut)

        def ev_empty(tt, yy):          # stop if the tank essentially empties to ambient
            return yy[0] * R_AIR * yy[1] / cfg.V_tank - cfg.P_amb * 1.0000001
        ev_empty.terminal = False; ev_empty.direction = -1
        if vent_open:
            evs.append(ev_empty)

        def ev_cold(tt, yy):           # physical-validity floor (see T_FLOOR)
            return yy[1] - T_FLOOR
        ev_cold.terminal = True; ev_cold.direction = -1
        evs.append(ev_cold)

        sol = solve_ivp(budgeted(f, FILL_MAX_EVALS, "Tank fill", n_evals), (t, t_next), y, method=cfg.method, rtol=cfg.rtol,
                        atol=list(FILL_ATOL), dense_output=True, events=evs or None, max_step=max(dt_out, 1e-3))
        if not sol.success:
            raise RuntimeError(f"ODE solver failed: {sol.message}")
        t_stop = sol.t[-1]
        n = max(int(np.ceil((t_stop - t) / dt_out)), 2)
        ts = np.linspace(t, t_stop, n + 1)
        ys = sol.sol(ts)
        T_list.append(ts); M_list.append(ys[0]); Tm_list.append(ys[1])
        ON_list.append(np.full(ts.size, comp_on)); VO_list.append(np.full(ts.size, vent_open))
        y = sol.y[:, -1].copy(); t = t_stop

        if sol.status == 1 and sol.t_events[-1].size:     # temperature floor reached: stop the whole run
            events_log.append((t, f"Gas temperature fell to {T_FLOOR:.0f} K: run stopped (physically invalid)"))
            warns.append(f"The gas temperature fell to {T_FLOOR:.0f} K at t = {t:.1f} s, so the run was stopped. "
                         "The external cooler removed more energy than the gas holds; below this the ideal-gas "
                         "model is invalid (air liquefies near 80 K). Reduce the cooling or the run time.")
            break

        # state changes
        if comp_on and sol.status == 1 and cfg.P_cutoff is not None and sol.t_events[0].size:   # cut-off reached
            comp_on = False; t_cut = t
            events_log.append((t, "Pressure switch reached cut-off: compressor stopped"))
        elif comp_on and abs(t - cfg.t_fill_max) < 1e-12:
            comp_on = False; t_cut = t
            events_log.append((t, "Fill time limit reached: compressor stopped"))
        if cfg.t_vent_open is not None and abs(t - cfg.t_vent_open) < 1e-12 and cfg.CdA_vent > 0:
            vent_open = True
            events_log.append((t, "Vent/launch valve opened"))

    tt = np.concatenate(T_list); m = np.concatenate(M_list); T = np.concatenate(Tm_list)
    on = np.concatenate(ON_list); vo = np.concatenate(VO_list)
    data, summary = postprocess(cfg, tt, m, T, on, vo)
    summary["t_cutoff"] = t_cut
    summary["m0"] = m0
    if np.any(data["T2"][on] > cfg.T2_limit):
        warns.append(f"Compressor discharge temperature exceeded its limit of {cfg.T2_limit - 273.15:.0f} °C.")
    if np.any(data["P"] > cfg.P_tank_limit):
        warns.append("Tank pressure exceeded the tank's rated pressure.")
    if np.max(T) > 1000.0:
        warns.append(f"Tank gas reached {np.max(T) - 273.15:.0f} °C. Above about 1000 K the constant-specific-heat "
                     "ideal-gas model is no longer accurate, and a real tank would have failed long before. Treat these "
                     "numbers as a model limit, not a prediction.")
    return FillResult(cfg=cfg.as_dict(), t=tt, data=data, summary=summary, events=events_log, warnings=warns)


def postprocess(cfg: FillConfig, t, m, T, on, vo):
    """Derived properties, trapezoid-integrated transfers and conservation residuals."""
    d = devices(cfg, m, T, on, vo)
    P = d["P"]
    # stored quantities
    U = m * CV_AIR * T
    H = m * CP_AIR * T
    Phi = m * nonflow_exergy(T, P, cfg.T_amb, cfg.P_amb)       # stored non-flow exergy (J)
    S = m * s_air(T, P)
    # flow quantities
    h_i = CP_AIR * d["T3"]; h_e = CP_AIR * T
    s_i = s_air(d["T3"], d["P2"]); s_e = s_air(T, P)
    psi_i = flow_exergy(d["T3"], d["P2"], cfg.T_amb, cfg.P_amb)
    psi_e = flow_exergy(T, P, cfg.T_amb, cfg.P_amb)

    def cum(y):
        return cumulative_trapezoid(y, t, initial=0.0)

    C = dict(
        m_in=cum(d["m_in"]), m_out=cum(d["m_out"]),
        H_in=cum(d["m_in"] * h_i), H_out=cum(d["m_out"] * h_e),
        H_atm=cum(d["m_in"] * CP_AIR * cfg.T_in),
        W_comp=cum(d["W_comp"]), W_elec=cum(d["W_elec"]),
        Q_ac=cum(d["Q_ac"]), Q_wall=cum(d["Q_wall"]), Q_ext=cum(d["Q_ext"]),
        S_in=cum(d["m_in"] * s_i), S_out=cum(d["m_out"] * s_e),
        S_Q=cum(d["Q_wall"] / cfg.T_amb + d["Q_ext"] / T),
        Psi_in=cum(d["m_in"] * psi_i), Psi_out=cum(d["m_out"] * psi_e),
    )
    # residuals (independent post-processing checks)
    mass_res = (m - m[0]) - (C["m_in"] - C["m_out"])
    energy_res = (U - U[0]) - (C["Q_wall"] + C["Q_ext"] + C["H_in"] - C["H_out"])
    # big CV: compressor + aftercooler + tank, inlet = ambient air at state 1
    big_res = (U - U[0]) - (C["H_atm"] - C["W_comp"] + C["Q_ac"] + C["Q_wall"] + C["Q_ext"] - C["H_out"])
    S_gen_tank = (S - S[0]) - C["S_in"] + C["S_out"] - C["S_Q"]
    # compressor + aftercooler entropy generation (instantaneous, extension)
    sgen_comp = d["m_in"] * (CP_AIR * np.log(d["T2"] / cfg.T_in) - R_AIR * np.log(d["r"]))
    sgen_ac = d["m_in"] * CP_AIR * np.log(d["T3"] / d["T2"]) - d["Q_ac"] / cfg.T_amb
    S_gen_devices = cum(sgen_comp + sgen_ac)

    U_scale = max(np.max(np.abs(U - U[0])), C["H_in"][-1], 1e-12)
    m_scale = max(np.max(np.abs(m - m[0])), C["m_in"][-1], 1e-15)

    data = dict(t=t, m=m, T=T, P=P, U=U, H=H, Phi=Phi, S=S, comp_on=on.astype(bool), vent_open=vo.astype(bool),
                rho=m / cfg.V_tank, v=cfg.V_tank / m,
                **{k: d[k] for k in ("P2", "r", "m_in", "T2", "T3", "W_comp", "Q_ac", "W_elec", "Q_wall", "Q_ext", "m_out")},
                **{"cum_" + k: v for k, v in C.items()},
                mass_res=mass_res, energy_res=energy_res, big_res=big_res,
                S_gen_tank=S_gen_tank, S_gen_devices=S_gen_devices,
                sgen_comp=sgen_comp, sgen_ac=sgen_ac)

    i_on = np.where(on)[0]
    summary = dict(
        P_final=P[-1], T_final=T[-1], m_final=m[-1], P_max=P.max(), T_max=T.max(),
        T2_max=float(d["T2"][i_on].max()) if i_on.size else cfg.T_in,
        mass_added=C["m_in"][-1], mass_vented=C["m_out"][-1],
        W_comp_total=C["W_comp"][-1], W_elec_total=C["W_elec"][-1],
        Q_ac_total=C["Q_ac"][-1], Q_wall_total=C["Q_wall"][-1], Q_ext_total=C["Q_ext"][-1],
        H_in_total=C["H_in"][-1], H_out_total=C["H_out"][-1],
        dU=U[-1] - U[0], U_final=U[-1], Phi_final=Phi[-1], Phi_initial=Phi[0], dPhi=Phi[-1] - Phi[0],
        mass_res_max=float(np.max(np.abs(mass_res))), mass_res_rel=float(np.max(np.abs(mass_res)) / m_scale),
        energy_res_max=float(np.max(np.abs(energy_res))), energy_res_rel=float(np.max(np.abs(energy_res)) / U_scale),
        big_res_max=float(np.max(np.abs(big_res))), big_res_rel=float(np.max(np.abs(big_res)) / U_scale),
        S_gen_tank_total=float(S_gen_tank[-1]), S_gen_devices_total=float(S_gen_devices[-1]),
        S_gen_tank_min=float(np.min(S_gen_tank)),
        X_destroyed=float(cfg.T_amb * (S_gen_tank[-1] + S_gen_devices[-1])),
        # second-law efficiency of charging: stored exergy gained per unit electrical work
        eta_II=float((Phi[-1] - Phi[0]) / C["W_elec"][-1]) if C["W_elec"][-1] > 0 else float("nan"),
    )
    # steady-flow comparison: same mass delivered by a compressor running continuously at the FINAL ratio
    if C["m_in"][-1] > 0:
        r_f = max((P[i_on[-1]] + cfg.dP_line) / cfg.P_in, 1.0) if i_on.size else 1.0
        T2_f = float(compressor_T2_vec(cfg.T_in, r_f, cfg.eta_s))
        summary["W_steady_equiv"] = C["m_in"][-1] * CP_AIR * (cfg.T_in - T2_f)
        summary["r_final"] = r_f
    else:
        summary["W_steady_equiv"] = 0.0; summary["r_final"] = 1.0
    return data, summary


# ---------------------------------------------------------------------------------------------
# independent fixed-step RK4 (no events) for convergence studies
# ---------------------------------------------------------------------------------------------
def rk4_fill(cfg: FillConfig, dt: float, t_end: float | None = None, comp_on: bool = True, vent_open: bool = False):
    """Classical 4th-order Runge–Kutta with constant step.  Returns (t, m, T)."""
    t_end = cfg.t_end if t_end is None else t_end
    n = int(round(t_end / dt))
    m = cfg.P0_tank * cfg.V_tank / (R_AIR * cfg.T0_tank); T = cfg.T0_tank
    ts = np.empty(n + 1); ms = np.empty(n + 1); Ts = np.empty(n + 1)
    ts[0], ms[0], Ts[0] = 0.0, m, T

    def F(m_, T_):
        a, b = rhs(cfg, m_, T_, comp_on, vent_open)
        return float(a), float(b)

    for i in range(n):
        k1 = F(m, T)
        k2 = F(m + 0.5 * dt * k1[0], T + 0.5 * dt * k1[1])
        k3 = F(m + 0.5 * dt * k2[0], T + 0.5 * dt * k2[1])
        k4 = F(m + dt * k3[0], T + dt * k3[1])
        m += dt / 6.0 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0])
        T += dt / 6.0 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1])
        ts[i + 1], ms[i + 1], Ts[i + 1] = (i + 1) * dt, m, T
    return ts, ms, Ts


def time_to_pressure(res: FillResult, P_target: float) -> float | None:
    """First time the tank reaches P_target (linear interpolation), or None."""
    P = res.data["P"]; t = res.t
    idx = np.where(P >= P_target)[0]
    if idx.size == 0:
        return None
    i = idx[0]
    if i == 0:
        return 0.0
    return float(t[i - 1] + (P_target - P[i - 1]) * (t[i] - t[i - 1]) / (P[i] - P[i - 1]))
