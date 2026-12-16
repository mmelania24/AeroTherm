"""
AFTERCOOLER — SSSF heat exchanger downstream of the compressor.  [AME 310 cheat sheet H: "Compressor + aftercooler"]

Control volume: the AIR SIDE of the aftercooler (one inlet 2, one exit 3).
Assumptions: SSSF, W_dot = 0 (no shaft), delta KE = delta PE = 0, negligible air-side pressure drop
(P_3 = P_2), ideal gas, constant Cp.  The cold side is ambient air (or cooling water) at T_c.

Effectiveness model:  T_3 = T_2 - eps (T_2 - T_c),   0 <= eps <= 1
    eps = 0  -> no cooling (T_3 = T_2);   eps = 1 -> ideal cooler (T_3 = T_c)
Energy equation (course sign, Q > 0 IN):
    Q_dot = m_dot (h_3 - h_2) = m_dot Cp (T_3 - T_2)   -> negative (heat removed)
Optional cooling water stream (course example X4):  m_dot_w = -Q_dot / (c_w dT_w)
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .constants import CP_AIR


@dataclass
class AftercoolerState:
    T2: float
    T3: float
    Q_dot: float      # W, course sign (negative = heat leaves the air)
    s_gen_dot: float  # W/K, includes heat transfer to the sink at T_c (extension)
    eps: float


def aftercooler(T2: float, T_c: float, m_dot: float, eps: float, cp: float = CP_AIR) -> AftercoolerState:
    if not (0.0 <= eps <= 1.0):
        raise ValueError("Aftercooler effectiveness must satisfy 0 <= eps <= 1.")
    if T2 <= 0 or T_c <= 0:
        raise ValueError("Temperatures must be absolute (K) and positive.")
    T3 = T2 - eps * (T2 - T_c)
    Q = m_dot * cp * (T3 - T2)
    # Entropy balance on air side + sink (P3 = P2): S_gen = m cp ln(T3/T2) - Q/T_c
    s_gen = m_dot * cp * np.log(T3 / T2) - Q / T_c
    return AftercoolerState(T2=T2, T3=T3, Q_dot=Q, s_gen_dot=float(s_gen), eps=eps)


def cooling_water_flow(Q_dot_air: float, dT_water: float, c_water: float = 4180.0) -> float:
    """Water flow that absorbs the heat removed from the air:  m_w = -Q_air / (c_w dT_w)."""
    if dT_water <= 0:
        raise ValueError("Water temperature rise must be positive.")
    return -Q_dot_air / (c_water * dT_water)
