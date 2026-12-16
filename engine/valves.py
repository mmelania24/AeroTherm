"""
VALVES — two physically DIFFERENT flow restrictions, each with its own control volume.

(a) THROTTLING VALVE / REGULATOR  (AME 310 cheat sheet G: "Throttle valve / porous plug")
    CV: the valve body, inlet i, exit e far enough downstream that the jet has mixed out.
    SSSF, Q = 0, W = 0, delta KE ~ 0, delta PE = 0  ->  h_i = h_e ;  ideal gas -> T_i = T_e.
    Pressure drops, enthalpy is unchanged; the process is irreversible (s_gen > 0).

(b) DISCHARGE ORIFICE / NOZZLE  (Borgnakke Ch. 4 nozzle + compressible-flow extension)
    CV: from the tank's stagnant gas (stagnation state P0, T0) to the orifice THROAT.
    SSSF, adiabatic, no work, KE is RETAINED (the gas accelerates), flow to the throat is
    isentropic.  Mass flow through a throat of effective area Cd*A:
        unchoked (P_b/P0 > critical): m = Cd A P0 sqrt( 2k/((k-1) R T0) [ pr^(2/k) - pr^((k+1)/k) ] )
        choked   (P_b/P0 <= critical = (2/(k+1))^(k/(k-1)) = 0.528):
                 m = Cd A P0 sqrt(k/(R T0)) (2/(k+1))^((k+1)/(2(k-1)))
    Energy: h0 = h_throat + V_throat^2/2  (stagnation enthalpy conserved).
    Downstream of the throat the jet's KE is dissipated by mixing in the receiver.
"""
from __future__ import annotations

import numpy as np

from .constants import CP_AIR, R_AIR, K_AIR


def throttle(P_i: float, T_i: float, P_e: float, cp: float = CP_AIR, R: float = R_AIR) -> dict:
    """Isenthalpic throttling of an ideal gas: T_e = T_i, s_gen = R ln(P_i/P_e) per kg."""
    if P_e > P_i:
        raise ValueError("A throttling valve can only reduce pressure (P_e <= P_i).")
    return {"T_e": T_i, "h_change": 0.0, "s_gen_per_kg": R * np.log(P_i / P_e)}


def critical_pressure_ratio(k: float = K_AIR) -> float:
    return (2.0 / (k + 1.0)) ** (k / (k - 1.0))


# Regularisation band of the orifice law. Near equal pressures the subsonic law behaves like
# m ~ CdA sqrt(2 rho dP): its slope dm/d(dP) is infinite at dP = 0. When two finite volumes equalise through a
# valve (catapult tank -> cylinder, tank vent -> ambient), that infinite slope makes the ODE solvers take ever smaller
# steps. In one unattended development run this grew a process past 40 GB (see docs/INCIDENT_MEMORY.md). Inside the
# band 1 - P_low/P_high < X_LIN the flow is made linear in the pressure difference, continuous with the exact law at
# the band edge. It changes the flow only while the two pressures are within 0.1 % of each other.
X_LIN = 1.0e-3


def orifice_mass_flow(P_up, T_up, P_down, CdA: float, k: float = K_AIR, R: float = R_AIR):
    """
    Isentropic-nozzle mass flow from an upstream reservoir (P_up, T_up) into a receiver at P_down.
    Returns a SIGNED flow: positive from up -> down.  If P_down > P_up the roles swap
    (reverse flow, using the downstream reservoir temperature is the caller's job; here the
    receiver temperature is assumed equal to T_up for the reverse branch).
    For 1 - P_low/P_high < X_LIN the flow is linear in the pressure difference (regularisation, see X_LIN).
    Vectorised.
    """
    P_up = np.asarray(P_up, float); P_down = np.asarray(P_down, float)
    # floor only guards the solver's trial stages, which can overshoot into T <= 0 during a fast blowdown (a real
    # state never gets near it: the fill model stops at T_FLOOR = 100 K)
    T_up = np.maximum(np.asarray(T_up, float), 1.0)
    sign = np.where(P_up >= P_down, 1.0, -1.0)
    Ph = np.maximum(P_up, P_down); Pl = np.minimum(P_up, P_down)
    pr = Pl / Ph
    crit = critical_pressure_ratio(k)
    choked = pr <= crit
    gam = (2.0 / (k + 1.0)) ** ((k + 1.0) / (2.0 * (k - 1.0)))
    m_choked = CdA * Ph * np.sqrt(k / (R * T_up)) * gam
    x = 1.0 - pr                                   # 0 at equal pressures
    pr_c = np.clip(pr, crit, 1.0 - X_LIN)          # evaluate the exact law no closer to pr = 1 than the band edge
    term = np.maximum(pr_c ** (2.0 / k) - pr_c ** ((k + 1.0) / k), 0.0)
    m_sub = CdA * Ph * np.sqrt(2.0 * k / ((k - 1.0) * R * T_up) * term)
    m_sub = np.where(x < X_LIN, m_sub * x / X_LIN, m_sub)   # linear in dP inside the band (finite slope)
    return sign * np.where(choked, m_choked, m_sub)


def throat_state(P0: float, T0: float, P_back: float, k: float = K_AIR, R: float = R_AIR, cp: float = CP_AIR) -> dict:
    """Throat temperature, pressure and velocity for display (energy: h0 = h_t + V_t^2/2)."""
    crit = critical_pressure_ratio(k)
    pt = max(P_back / P0, crit)
    Tt = T0 * pt ** ((k - 1.0) / k)
    Vt = np.sqrt(max(2.0 * cp * (T0 - Tt), 0.0))
    return {"P_t": pt * P0, "T_t": Tt, "V_t": Vt, "choked": P_back / P0 <= crit,
            "mach": Vt / np.sqrt(k * R * Tt)}
