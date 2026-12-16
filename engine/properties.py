"""
Ideal-gas property relations for air with constant specific heats
(AME 310 cheat sheet section A, Borgnakke Ch. 3/5/6).

    P v = R T            (ideal-gas law)
    u = Cv T,  h = Cp T  (reference u = h = 0 at T = 0 K; only DIFFERENCES matter,
                          and h = u + P v = u + R T holds exactly because Cp - Cv = R)
    s - s_ref = Cp ln(T/T_ref) - R ln(P/P_ref)   (Borgnakke Eq. 6.16)

All functions accept floats or NumPy arrays and return SI units.
"""
from __future__ import annotations

import numpy as np

from .constants import CP_AIR, CV_AIR, R_AIR, T_REF, P_REF


def _check_positive(name: str, value) -> None:
    arr = np.asarray(value, dtype=float)
    if not np.all(np.isfinite(arr)) or np.any(arr <= 0):
        raise ValueError(f"{name} must be a positive, finite absolute value (got {value!r}).")


def specific_volume(T, P, R: float = R_AIR):
    """v = R T / P   [m^3/kg]."""
    return R * np.asarray(T, float) / np.asarray(P, float)


def density(T, P, R: float = R_AIR):
    """rho = P / (R T)   [kg/m^3]."""
    return np.asarray(P, float) / (R * np.asarray(T, float))


def mass_in_volume(P, V, T, R: float = R_AIR):
    """m = P V / (R T)   [kg]  (cheat sheet: 'mass in a volume')."""
    return np.asarray(P, float) * V / (R * np.asarray(T, float))


def pressure(m, V, T, R: float = R_AIR):
    """P = m R T / V   [Pa]."""
    return np.asarray(m, float) * R * np.asarray(T, float) / V


def u(T, cv: float = CV_AIR):
    """Specific internal energy u = Cv T   [J/kg]."""
    return cv * np.asarray(T, float)


def h(T, cp: float = CP_AIR):
    """Specific enthalpy h = Cp T = u + P v   [J/kg]."""
    return cp * np.asarray(T, float)


def s(T, P, cp: float = CP_AIR, R: float = R_AIR, T_ref: float = T_REF, P_ref: float = P_REF):
    """Specific entropy relative to (T_ref, P_ref): s = Cp ln(T/T_ref) - R ln(P/P_ref)   [J/kg.K]."""
    return cp * np.log(np.asarray(T, float) / T_ref) - R * np.log(np.asarray(P, float) / P_ref)


def nonflow_exergy(T, P, T0: float, P0: float, cv: float = CV_AIR, cp: float = CP_AIR, R: float = R_AIR):
    """
    Specific NON-FLOW (closed-system) exergy of stored gas, dead state (T0, P0):
        phi = (u - u0) + P0 (v - v0) - T0 (s - s0)          [J/kg]
    This is the maximum useful work obtainable from 1 kg of gas held in a tank when
    it is brought to equilibrium with the surroundings (Borgnakke Ch. 8).
    """
    T = np.asarray(T, float); P = np.asarray(P, float)
    v, v0 = R * T / P, R * T0 / P0
    ds = cp * np.log(T / T0) - R * np.log(P / P0)
    return cv * (T - T0) + P0 * (v - v0) - T0 * ds


def flow_exergy(T, P, T0: float, P0: float, V: float = 0.0, cp: float = CP_AIR, R: float = R_AIR):
    """
    Specific FLOW exergy of a stream (Borgnakke Ch. 8):
        psi = (h - h0) - T0 (s - s0) + V^2/2               [J/kg]
    Differs from phi by the flow work: psi = phi + (P - P0) v.
    """
    T = np.asarray(T, float); P = np.asarray(P, float)
    ds = cp * np.log(T / T0) - R * np.log(P / P0)
    return cp * (T - T0) - T0 * ds + 0.5 * V * V
