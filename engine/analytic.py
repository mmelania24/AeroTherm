"""
INDEPENDENT ANALYTICAL REFERENCE SOLUTIONS.

These closed-form results are derived by hand (derivations in docs/THERMODYNAMIC_MODEL.md and
the Validation page) and coded here WITHOUT calling the numerical solver, so comparing them with
the simulation is a genuine verification of the numerical model.  Several reproduce formulas from
the AME 310 final cheat sheet ("Derivations she might ask for").
"""
from __future__ import annotations

import numpy as np

from .constants import CP_AIR, CV_AIR, R_AIR, K_AIR


def fill_constant_inlet(t, m0, T0, m_dot, T_i, hA=0.0, T_amb=None, cp=CP_AIR, cv=CV_AIR):
    """
    Rigid tank filled at constant m_dot with constant inlet temperature T_i, wall loss hA(T - T_amb).
        m cv dT/dt = B - A T,   A = m_dot cv + hA,   B = m_dot cp T_i + hA T_amb,   m = m0 + m_dot t
    Solution (separate variables with dm = m_dot dt):
        T = B/A + (T0 - B/A) (m0/m)^(A/(cv m_dot))
    hA = 0 reduces to T = k T_i + (T0 - k T_i) m0/m  (insulated fill).
    """
    t = np.asarray(t, float)
    T_amb = T_i if T_amb is None else T_amb
    m = m0 + m_dot * t
    A = m_dot * cv + hA
    B = m_dot * cp * T_i + hA * T_amb
    return m, B / A + (T0 - B / A) * (m0 / m) ** (A / (cv * m_dot))


def insulated_fill_T2_from_P2(P2, P1, T1, T_i, k=K_AIR):
    """AME 310 cheat sheet J:  T2 = k T_i P2 / (P2 + P1 (k T_i / T1 - 1))   (insulated, rigid, ideal gas)."""
    return k * T_i * P2 / (P2 + P1 * (k * T_i / T1 - 1.0))


def evacuated_fill_T2(T_i, k=K_AIR):
    """Insulated rigid tank, initially evacuated:  u2 = h_i  ->  T2 = k T_i."""
    return k * T_i


def mass_admitted_insulated(P1, P2, V, T_i, k=K_AIR, R=R_AIR):
    """Cheat sheet J: m_i = V (P2 - P1) / (k R T_i)."""
    return V * (P2 - P1) / (k * R * T_i)


def closed_tank_cooling(t, T0, T_amb, m, hA, cv=CV_AIR):
    """Sealed rigid tank (control mass): m cv dT/dt = -hA (T - T_amb)  ->  exponential, tau = m cv / hA."""
    tau = m * cv / hA
    return T_amb + (T0 - T_amb) * np.exp(-np.asarray(t, float) / tau), tau


def choked_blowdown(t, P0, T0, V, CdA, k=K_AIR, R=R_AIR):
    """
    Adiabatic (isentropic) blowdown of a rigid tank through a choked orifice.
        drho/dt = -a rho0 (rho/rho0)^((k+1)/2),   a = CdA * Gamma * sqrt(k R T0) / V
        rho/rho0 = (1 + (k-1)/2 a t)^(-2/(k-1)),   P/P0 = (rho/rho0)^k,   T/T0 = (rho/rho0)^(k-1)
    Valid only while the flow stays choked.
    """
    gam = (2.0 / (k + 1.0)) ** ((k + 1.0) / (2.0 * (k - 1.0)))
    a = CdA * gam * np.sqrt(k * R * T0) / V
    z = (1.0 + 0.5 * (k - 1.0) * a * np.asarray(t, float)) ** (-2.0 / (k - 1.0))
    return P0 * z ** k, T0 * z ** (k - 1.0)


def lumped_step_response(t, T0, T_inf, tau):
    """Course 'well-stirred tank' / lumped body solution:  T = T_inf + (T0 - T_inf) e^(-t/tau)."""
    return T_inf + (T0 - T_inf) * np.exp(-np.asarray(t, float) / tau)


def polytropic_work(P1, V1, P2, V2, n):
    """Closed-system polytropic boundary work (cheat sheet C):  W = (P2 V2 - P1 V1)/(1 - n)."""
    if abs(n - 1.0) < 1e-12:
        return P1 * V1 * np.log(V2 / V1)
    return (P2 * V2 - P1 * V1) / (1.0 - n)


def isa_reference():
    """
    Values printed in the U.S. Standard Atmosphere, 1976 (NOAA/NASA/USAF) table, used to check
    engine/atmosphere.py:  (altitude m, T K, P Pa, rho kg/m^3)
    """
    return [(0.0, 288.15, 101325.0, 1.2250),
            (1000.0, 281.65, 89876.0, 1.1117),
            (2000.0, 275.15, 79501.0, 1.0066),
            (3000.0, 268.65, 70121.0, 0.90925)]


# ------------------------------------------------------------------------------------------
# Worked problems from the AME 310 course materials (values quoted in the course solutions)
# ------------------------------------------------------------------------------------------
COURSE_X4 = dict(  # "Compressor + aftercooler (two devices)", course practice problem X4
    m_dot=0.5, P1=100.0, T1=300.0, P2=600.0, T2=500.0, T3=310.0, dT_water=10.0,
    W_dot_kW=-100.4, Q_dot_kW=-95.4, m_water=2.28)

COURSE_STIRRED_TANK = dict(  # Final exam sample, well-stirred tank (Ex. 5)
    m=45.0, c=4.18, T1=45.0, Ti=45.0, m_dot=0.075, Q_dot=-7.6, W_dot=-0.6,
    T_inf=22.7, tau_s=600.0, table=[(0, 45.0), (600, 30.9), (1200, 25.7), (1800, 23.8), (3600, 22.7)])

COURSE_SAMPLE15 = dict(  # Final sample 15: rigid tank, variable inlet T, resistor, heat loss, cooling
    V=1.0, P1=100.0, T1=300.0, P2=600.0, T2=550.0, T3=350.0, Q_fill=-40.0,
    m1=1.161, m2=3.801, m_i=2.640, H_in=935.0, E=354.2, T_in_shutoff=405.6, Q23=-545.1, P3=381.8)
