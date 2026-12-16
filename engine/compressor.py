"""
COMPRESSOR — steady-state, steady-flow (SSSF) device.  [Borgnakke Ch. 4 / AME 310 Lecture 15]

Control volume: the compressor casing, one inlet (i = state 1) and one exit (e = state 2).
Assumptions (course "Assumptions at a Glance"):
    SSSF  ->  m_dot_i = m_dot_e = m_dot,  (dE/dt)_cv = 0
    adiabatic (Q_dot = 0) unless a heat loss is specified
    delta KE = delta PE = 0
    air = ideal gas with constant specific heats (Table A.5)

Energy equation (course form, W > 0 OUT):
    W_dot = m_dot (h_i - h_e) = m_dot Cp (T_1 - T_2)   ->  negative (work IN)

The exit temperature T_2 needs a device model.  Three are offered:
    "prescribed": T_2 given directly (exactly how AME 310 problems are posed)
    "isentropic": T_2s = T_1 r^((k-1)/k),  T_2 = T_1 + (T_2s - T_1)/eta_s
                  [Borgnakke Ch. 7 — EXTENSION beyond the AME 310 syllabus]
    "polytropic": T_2 = T_1 r^((n-1)/n)  (P v^n = const along the compression path,
                  the course's polytropic relation applied to the flowing gas)

Quasi-steady use with a tank: during tank filling the discharge pressure is
    P_2(t) = P_tank(t) + dP_line
which changes slowly compared with the residence time of gas inside the compressor,
so the SSSF equations are applied at each instant (justified numerically in
docs/THERMODYNAMIC_MODEL.md).
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

import numpy as np

from .constants import CP_AIR, R_AIR, K_AIR
from .properties import _check_positive


@dataclass
class CompressorState:
    P1: float          # Pa   inlet pressure (absolute)
    T1: float          # K    inlet temperature
    P2: float          # Pa   exit pressure (absolute)
    T2: float          # K    actual exit temperature
    T2s: float         # K    ideal (isentropic) exit temperature, for reference
    r: float           # -    pressure ratio P2/P1 (>= 1)
    m_dot: float       # kg/s mass flow rate
    w: float           # J/kg specific work, course sign (negative = work in)
    W_dot: float       # W    power, course sign (negative = work in)
    W_dot_in: float    # W    magnitude of power input = -W_dot
    s_gen_dot: float   # W/K  entropy generation rate (extension, >= 0 required)
    compressing: bool  # False when r == 1 (check-valve bypass, no compression)

    def as_dict(self):
        return asdict(self)


def isentropic_exit_T(T1, r, k: float = K_AIR):
    """T_2s = T_1 r^((k-1)/k)."""
    return np.asarray(T1, float) * np.asarray(r, float) ** ((k - 1.0) / k)


def compressor(P1: float, T1: float, P2: float, m_dot: float, *, model: str = "isentropic",
               eta_s: float = 0.80, n: float = 1.3, T2_prescribed: float | None = None,
               cp: float = CP_AIR, R: float = R_AIR) -> CompressorState:
    """Evaluate one SSSF compressor state.  All inputs SI (Pa, K, kg/s)."""
    _check_positive("Inlet pressure P1", P1)
    _check_positive("Inlet temperature T1", T1)
    _check_positive("Exit pressure P2", P2)
    if not np.isfinite(m_dot) or m_dot < 0:
        raise ValueError("Mass flow rate must be finite and >= 0.")
    k = cp / (cp - R)
    r_raw = P2 / P1
    # If the downstream pressure is BELOW the inlet pressure the air would flow
    # through without compression (a check-valve bypass): r is clamped to 1.
    compressing = r_raw > 1.0
    r = max(r_raw, 1.0)
    T2s = float(isentropic_exit_T(T1, r, k))

    if model == "isentropic":
        if not (0.0 < eta_s <= 1.0):
            raise ValueError("Isentropic efficiency must satisfy 0 < eta_s <= 1.")
        T2 = T1 + (T2s - T1) / eta_s
    elif model == "polytropic":
        if not (1.0 <= n <= 2.0):
            raise ValueError("Polytropic exponent must be between 1 (isothermal) and 2.")
        T2 = T1 * r ** ((n - 1.0) / n)
    elif model == "prescribed":
        if T2_prescribed is None:
            raise ValueError("model='prescribed' needs T2_prescribed.")
        _check_positive("Prescribed exit temperature", T2_prescribed)
        T2 = float(T2_prescribed)
    else:
        raise ValueError(f"Unknown compressor model '{model}'.")

    w = cp * (T1 - T2)                 # J/kg, course sign: negative = work in
    W_dot = m_dot * w
    s_gen = m_dot * (cp * np.log(T2 / T1) - R * np.log(r))   # adiabatic device
    return CompressorState(P1=P1, T1=T1, P2=r * P1, T2=T2, T2s=T2s, r=r, m_dot=m_dot,
                           w=w, W_dot=W_dot, W_dot_in=-W_dot, s_gen_dot=float(s_gen),
                           compressing=compressing)


def compressor_T2_vec(T1, r, eta_s, k: float = K_AIR):
    """Vectorised isentropic-efficiency exit temperature (used by the transient solver)."""
    r = np.maximum(np.asarray(r, float), 1.0)
    T2s = T1 * r ** ((k - 1.0) / k)
    return T1 + (T2s - T1) / eta_s


def volumetric_efficiency(r, clearance: float, n: float = K_AIR):
    """
    Reciprocating (positive-displacement) compressor volumetric efficiency with a clearance
    volume fraction c:  eta_v = 1 + c - c r^(1/n).   With c = 0 the delivered mass flow is
    independent of pressure ratio (ideal positive-displacement pump).
    Clamped to >= 0 (no delivery once the re-expanding clearance gas fills the cylinder).
    """
    r = np.maximum(np.asarray(r, float), 1.0)
    return np.maximum(1.0 + clearance - clearance * r ** (1.0 / n), 0.0)
