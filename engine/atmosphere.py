"""
INTERNATIONAL STANDARD ATMOSPHERE (troposphere, 0-11 km), U.S. Standard Atmosphere 1976.
    T_std(h) = T0 - L h,          L = 0.0065 K/m
    P(h)     = P0 (T_std/T0)^(g/(R L))      (hydrostatics + ideal gas)
    rho      = P / (R T)                    (ideal-gas law)
Hot/cold day: an ISA deviation dT is added to the temperature (T = T_std + dT) while the
pressure-altitude relation is kept standard — a common engineering simplification (documented).
h is geometric altitude above mean sea level in metres; field_elev is added by the caller.
"""
from __future__ import annotations

import math

from .constants import ISA_T0, ISA_P0, ISA_LAPSE, ISA_EXP, R_AIR


def isa(h: float, dT: float = 0.0):
    """Return (T [K], P [Pa], rho [kg/m^3]) at altitude h [m] with ISA deviation dT [K]."""
    if h < -500 or h > 11_000:
        raise ValueError("ISA troposphere model valid for -500 m <= h <= 11 000 m.")
    T_std = ISA_T0 - ISA_LAPSE * h
    P = ISA_P0 * (T_std / ISA_T0) ** ISA_EXP
    T = T_std + dT
    if T <= 0:
        raise ValueError("ISA deviation gives a non-physical temperature.")
    return T, P, P / (R_AIR * T)
