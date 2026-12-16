"""
PROPELLER — actuator-disk (momentum theory) CONTROL VOLUME.

CV: a stream tube enclosing the propeller disk (area A = pi D^2 / 4), from far upstream
(velocity V, ambient pressure) to the far wake (velocity V_e, ambient pressure).
Assumptions: SSSF in the frame of the aircraft, incompressible (low Mach), uniform flow over the
disk, no swirl, adiabatic, delta PE = 0, the air's enthalpy is unchanged (temperature rise from the
small losses neglected) — so the energy equation keeps ONLY the KE change and the shaft work:

    mass:      m_dot = rho A (V + v_i)                    (v_i = induced velocity at the disk)
    momentum:  T = m_dot (V_e - V),        V_e = V + 2 v_i
    energy:    W_dot_ideal = m_dot (V_e^2 - V^2) / 2 = T (V + v_i)
              (course SSSF energy eq. with delta h = 0, Q = 0:  -W_dot = m_dot (V_e^2 - V^2)/2,
               i.e. shaft work IN becomes kinetic energy of the slipstream)

Real propellers have profile (blade drag) losses: W_dot_ideal = eta_prof * P_shaft.
Useful (propulsive) power = T V;  induced loss = T v_i;  profile loss = (1 - eta_prof) P_shaft.
Static thrust (V = 0):  T_0 = (2 rho A W_ideal^2)^(1/3).
"""
from __future__ import annotations

import math


def induced_velocity(T: float, V: float, rho: float, A: float) -> float:
    """v_i from T = 2 rho A v_i (V + v_i)."""
    return -0.5 * V + math.sqrt(0.25 * V * V + T / (2.0 * rho * A))


def thrust_from_power(P_ideal: float, V: float, rho: float, A: float) -> float:
    """
    Solve  P_ideal = T (V + v_i(T))  for T with Newton's method (fixed 12 iterations — the same
    algorithm is used in the browser flight model so that replays agree).
    """
    if P_ideal <= 0:
        return 0.0
    V = max(V, 0.0)
    T = (2.0 * rho * A * P_ideal * P_ideal) ** (1.0 / 3.0)       # static value as initial guess
    if V > 0:
        T = min(T, P_ideal / V)
    for _ in range(12):
        s = math.sqrt(0.25 * V * V + T / (2.0 * rho * A))
        vi = -0.5 * V + s
        f = T * (V + vi) - P_ideal
        df = (V + vi) + T / (4.0 * rho * A * s)
        T = max(T - f / df, 1e-9)
    return T


def prop_state(P_shaft: float, eta_prof: float, V: float, rho: float, D: float) -> dict:
    A = math.pi * D * D / 4.0
    P_ideal = eta_prof * P_shaft
    T = thrust_from_power(P_ideal, V, rho, A)
    vi = induced_velocity(T, max(V, 0.0), rho, A) if T > 0 else 0.0
    m_dot = rho * A * (max(V, 0.0) + vi)
    Ve = max(V, 0.0) + 2.0 * vi
    return dict(T=T, v_i=vi, V_e=Ve, m_dot=m_dot, A=A, P_ideal=P_ideal,
                P_useful=T * max(V, 0.0), P_induced=T * vi, P_profile=(1 - eta_prof) * P_shaft,
                eta_prop=(T * max(V, 0.0) / P_shaft) if P_shaft > 0 else 0.0)
