"""
ELECTRIC DRIVETRAIN + LUMPED COMPONENT THERMAL MODELS (battery, ESC, motor).

BATTERY PACK  (Ns cells in series x Np strings in parallel)
    open-circuit voltage   V_oc = Ns * OCV(SOC),   OCV linear between 3.50 V (SOC = 0) and 4.20 V (SOC = 1)
                            (a linearised LiPo-type curve — a stated modelling assumption, not measured data)
    pack resistance        R_pack = Ns * R_cell / Np
    terminal power demand  P_t = V_t I = V_oc I - I^2 R_pack
        => I = (V_oc - sqrt(V_oc^2 - 4 R_pack P_t)) / (2 R_pack)      (smaller root = normal operation)
    Joule heating          Q_batt = I^2 R_pack   ( = Ns*Np * (I/Np)^2 * R_cell, i.e. the sum over every cell )
    chemical power         P_chem = V_oc I = P_t + Q_batt                (electrical energy balance)
    state of charge        dSOC/dt = -I / (3600 * Np * C_cell[Ah])

ESC (speed controller):    P_esc_out = eta_esc P_t,   Q_esc = (1 - eta_esc) P_t
MOTOR:                     P_shaft = eta_m P_motor_in,  Q_motor = (1 - eta_m) P_motor_in

LUMPED THERMAL MODEL for each component (control mass, uniform temperature):
    m c dT/dt = Q_gen - hA_eff (T - T_amb)
This is the SAME first-order ODE as the AME 310 "well-stirred tank" problem
(m c dT/dt = Q - W + m_dot c (T_i - T)), so its step response is
    T(t) = T_inf + (T_0 - T_inf) e^(-t/tau),  T_inf = T_amb + Q_gen/hA_eff,  tau = m c / hA_eff.
Forced convection: hA_eff = hA_0 + hA_1 (V_cool / 10 m/s)^0.8 — the 0.8 exponent follows the
turbulent forced-convection scaling Nu ~ Re^0.8; V_cool is the cooling-air speed past the part.
Temperatures are COMPONENT-AVERAGE (lumped) values, not a spatial field.
"""
from __future__ import annotations

import math

OCV_EMPTY = 3.50   # V per cell at SOC = 0
OCV_FULL = 4.20    # V per cell at SOC = 1


def ocv_cell(soc: float) -> float:
    soc = min(max(soc, 0.0), 1.0)
    return OCV_EMPTY + (OCV_FULL - OCV_EMPTY) * soc


def battery_current(P_t: float, V_oc: float, R_pack: float):
    """Solve P_t = V_oc I - I^2 R for I.  Returns (I, P_t_delivered, limited_flag)."""
    if P_t <= 0:
        return 0.0, 0.0, False
    disc = V_oc * V_oc - 4.0 * R_pack * P_t
    if disc < 0:      # demand exceeds maximum power transfer V_oc^2/(4R): pack is power-limited
        I = V_oc / (2.0 * R_pack)
        return I, V_oc * I - I * I * R_pack, True
    return (V_oc - math.sqrt(disc)) / (2.0 * R_pack), P_t, False


def drivetrain(P_shaft_cmd: float, soc: float, p: dict):
    """
    Steady electrical chain for a commanded SHAFT power.  p holds the aircraft parameters
    (Ns, Np, R_cell, eta_esc, eta_m).  Returns a dict of powers (W), current (A), voltages (V).
    """
    Ns, Np = p["Ns"], p["Np"]
    V_oc = Ns * ocv_cell(soc)
    R_pack = Ns * p["R_cell"] / Np
    P_motor_in = P_shaft_cmd / p["eta_m"]
    P_t = P_motor_in / p["eta_esc"]
    I, P_t_del, limited = battery_current(P_t, V_oc, R_pack)
    if limited:
        P_motor_in = P_t_del * p["eta_esc"]
    P_shaft = P_motor_in * p["eta_m"]
    Q_batt = I * I * R_pack
    return dict(V_oc=V_oc, R_pack=R_pack, I=I, V_t=V_oc - I * R_pack, P_chem=V_oc * I, P_t=P_t_del,
                Q_batt=Q_batt, Q_esc=P_t_del * (1.0 - p["eta_esc"]), P_motor_in=P_motor_in,
                Q_motor=P_motor_in * (1.0 - p["eta_m"]), P_shaft=P_shaft, limited=limited)


def hA_eff(hA0: float, hA1: float, V_cool: float) -> float:
    return hA0 + hA1 * (max(V_cool, 0.0) / 10.0) ** 0.8


def lumped_euler(T: float, Q_gen: float, hA: float, T_amb: float, mc: float, dt: float) -> float:
    """One explicit-Euler step of  m c dT/dt = Q_gen - hA (T - T_amb)  (the update used in engine/flight.py)."""
    return T + dt * (Q_gen - hA * (T - T_amb)) / mc
