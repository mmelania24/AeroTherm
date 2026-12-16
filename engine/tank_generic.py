"""
GENERIC UNIFORM-STATE RIGID-TANK INTEGRATOR used to reproduce AME 310 worked problems whose inlet
conditions vary in ways the launch rig does not (e.g. final sample 15: inlet temperature depends on
the admitted mass, an electric resistor adds energy, a fixed total heat loss).

    dm/dt = m_dot_i
    d(m Cv T)/dt = Q_dot - W_dot + m_dot_i Cp T_i          (W_dot < 0 for electrical work IN)
"""
from __future__ import annotations

import numpy as np
from scipy.integrate import solve_ivp

from .constants import CP_AIR, CV_AIR, R_AIR
from .solver_guard import budgeted


def fill_generic(V, P1, T1, m_dot, T_in_of_a, Q_dot, W_dot, t_end, rtol=1e-11):
    m1 = P1 * V / (R_AIR * T1)

    def f(t, y):
        m, U = y
        a = m - m1
        return [m_dot, Q_dot - W_dot + m_dot * CP_AIR * T_in_of_a(a)]

    sol = solve_ivp(budgeted(f, 200_000, "Generic tank fill"), (0, t_end), [m1, m1 * CV_AIR * T1], method="DOP853", rtol=rtol, atol=[1e-12, 1e-6])
    m2, U2 = sol.y[:, -1]
    T2 = U2 / (m2 * CV_AIR)
    return dict(m1=m1, m2=m2, T2=T2, P2=m2 * R_AIR * T2 / V, U1=m1 * CV_AIR * T1, U2=U2)
