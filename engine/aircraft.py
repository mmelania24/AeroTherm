"""
AIRCRAFT ASSEMBLY -> flight-model parameters, centre of gravity, readiness checks and
quasi-steady performance (level flight power required, endurance, steady component temperatures).

The parameter dictionary returned by build_params() is the SINGLE source of truth shared by
  * the Python flight model (engine/flight.py),
  * the browser flight simulator (components/flight_sim.js receives it as JSON),
  * the performance/mission/investigation calculations.
"""
from __future__ import annotations

import math

from game.catalog import CATALOG, REQUIRED, BATTERY_POSITIONS, SLOTS
from .atmosphere import isa
from .constants import G0
from .electric import drivetrain, hA_eff, OCV_EMPTY, OCV_FULL
from .propeller import prop_state, induced_velocity

CL_ALPHA = 2 * math.pi * 0.80   # finite-wing lift slope ~ 5.0 /rad (thin-airfoil 2 pi, reduced for AR ~6)
CL0 = 0.25                      # cambered airfoil zero-alpha lift coefficient
FLAP_DCL = 0.35
FLAP_DCD = 0.020


def build_params(build: dict) -> dict:
    """Assemble an aircraft from a build dictionary {slot: part_id, payload_kg, battery_pos}."""
    missing = [s for s in REQUIRED if not build.get(s)]
    if missing:
        raise ValueError("Missing required components: " + ", ".join(SLOTS[s][0] for s in missing))
    C = {s: CATALOG[s][build[s]] for s in SLOTS if s not in ("payload",) and build.get(s)}
    fus, wing, gear = C["fuselage"], C["wing"], C["gear"]
    mot, prop, bat, esc = C["motor"], C["propeller"], C["battery"], C["esc"]
    cool = C.get("cooling", CATALOG["cooling"]["cool_none"])
    payload = float(build.get("payload_kg", 0.0))
    if payload < 0:
        raise ValueError("Payload mass cannot be negative.")
    if payload > fus["payload_max"] + 1e-9:
        raise ValueError(f"Payload exceeds the {fus['name']} bay limit of {fus['payload_max']} kg.")

    # ---- mass & CG -------------------------------------------------------------------------
    x_bat = BATTERY_POSITIONS.get(build.get("battery_pos", "mid"), 0.26)
    items = [
        (fus["mass"], fus["x_cg"]), (wing["mass"], fus["x_le"] + 0.45 * wing["chord"]),
        (C["htail"]["mass"], SLOTS["htail"][2]), (C["vtail"]["mass"], SLOTS["vtail"][2]),
        (gear["mass"], SLOTS["gear"][2]), (mot["mass"], SLOTS["motor"][2]), (prop["mass"], 0.0),
        (bat["mass"], x_bat), (esc["mass"], SLOTS["esc"][2]), (cool["mass"], SLOTS["cooling"][2]),
        (payload, fus["x_payload"]),
    ]
    mass = sum(m for m, _ in items)
    x_cg = sum(m * x for m, x in items) / mass
    c = wing["chord"]
    cg_mac = (x_cg - fus["x_le"]) / c                     # CG as a fraction of the mean chord
    x_np_mac = 0.45                                       # neutral point (rule-of-thumb tail volume)
    static_margin = x_np_mac - cg_mac

    S = wing["span"] * wing["chord"]
    AR = wing["span"] ** 2 / S
    CD0 = fus["CD0"] + wing["CD0"] + C["htail"]["CD0"] + C["vtail"]["CD0"] + cool["CD0"]
    alpha_stall = (wing["CLmax"] - CL0) / CL_ALPHA
    p = dict(
        mass=mass, payload=payload, x_cg=x_cg, cg_mac=cg_mac, static_margin=static_margin,
        S=S, AR=AR, e=wing["e"], span=wing["span"], chord=c, CL0=CL0, CLa=CL_ALPHA, CLmax=wing["CLmax"],
        alpha_stall=alpha_stall, CD0=CD0, CD0_gear_down=gear["CD0"], CD0_gear_up=gear["CD0_up"],
        retract=gear["retract"], skid=gear["skid"], flap_dCL=FLAP_DCL, flap_dCD=FLAP_DCD,
        D_prop=prop["D"], eta_prof=prop["eta_prof"], P_shaft_max=mot["P_max"], eta_m=mot["eta"],
        eta_esc=esc["eta"], I_esc_max=esc["I_max"], Ns=bat["Ns"], Np=bat["Np"], C_cell=bat["C"],
        R_cell=bat["R_cell"],
        mc_batt=bat["mass"] * bat["c"], hA0_b=bat["hA0"], hA1_b=bat["hA1"], T_lim_b=bat["T_limit"],
        mc_esc=esc["mass"] * esc["c"], hA0_e=esc["hA0"], hA1_e=esc["hA1"] * cool["esc_boost"], T_lim_e=esc["T_limit"],
        mc_mot=mot["mass"] * mot["c"], hA0_m=mot["hA0"], hA1_m=mot["hA1"], T_lim_m=mot["T_limit"],
        cool_frac=cool["cool_frac"],
        # handling (educational flight model)
        p_max=2.0, k_alpha=5.0, alpha_cmd_max=0.20, V_ctrl=9.0, gear_h=0.12, k_beta=3.0, r_max=0.9,
        mu_roll=0.04, mu_brake=0.45, mu_skid=0.6,
        names={s: C[s]["name"] for s in C}, build=dict(build),
    )
    # nose-heavy aircraft lose elevator authority (cannot reach high alpha for landing flare)
    if cg_mac < 0.20:
        p["alpha_cmd_max"] *= max(0.4, 1 - (0.20 - cg_mac) * 6)
    return p


def battery_energy_Wh(p: dict) -> float:
    """Integral of V_oc dQ for the linear OCV curve:  E = Ns Np C (OCV_empty + OCV_full)/2."""
    return p["Ns"] * p["Np"] * p["C_cell"] * 0.5 * (OCV_EMPTY + OCV_FULL)


def readiness(p: dict) -> list[tuple[str, bool, str]]:
    """Preflight checklist items: (item, pass, explanation)."""
    W = p["mass"] * G0
    _, _, rho = isa(0.0)
    V_stall = math.sqrt(2 * W / (rho * p["S"] * p["CLmax"]))
    T0 = prop_state(p["P_shaft_max"], p["eta_prof"], 0.0, rho, p["D_prop"])["T"]
    dt = drivetrain(p["P_shaft_max"], 1.0, p)
    items = [
        ("Centre of gravity within 15-35 % of the mean chord", 0.15 <= p["cg_mac"] <= 0.35,
         f"CG at {100 * p['cg_mac']:.0f} % MAC (static margin {100 * p['static_margin']:.0f} %)."),
        ("Static thrust exceeds 30 % of weight", T0 > 0.30 * W,
         f"Static thrust {T0:.1f} N vs weight {W:.1f} N (T/W = {T0 / W:.2f})."),
        ("ESC current rating covers full-throttle current", dt["I"] <= p["I_esc_max"],
         f"Full-throttle current {dt['I']:.1f} A vs ESC rating {p['I_esc_max']:.0f} A."),
        ("Wing loading allows a stall speed below 13 m/s", V_stall < 13.0,
         f"Sea-level stall speed {V_stall:.1f} m/s."),
        ("Battery can deliver full power", not dt["limited"], "Pack voltage sag stays within limits."),
    ]
    return items


def level_flight(p: dict, V: float, h: float = 0.0, dT_isa: float = 0.0, soc: float = 0.8, gear_up: bool = False):
    """
    Quasi-steady level flight at true airspeed V:  L = W,  T = D.
    Returns the full power chain:  battery chemical -> ESC -> motor -> shaft -> propeller -> thrust power.
    """
    T_amb, P_amb, rho = isa(h, dT_isa)
    W = p["mass"] * G0
    q = 0.5 * rho * V * V
    CL = W / (q * p["S"])
    CD0 = p["CD0"] + (p["CD0_gear_up"] if gear_up else p["CD0_gear_down"])
    CDi = CL * CL / (math.pi * p["e"] * p["AR"])
    D = q * p["S"] * (CD0 + CDi)
    vi = induced_velocity(D, V, rho, math.pi * p["D_prop"] ** 2 / 4)
    P_ideal = D * (V + vi)
    P_shaft = P_ideal / p["eta_prof"]
    feasible = CL <= p["CLmax"] and P_shaft <= p["P_shaft_max"]
    dtr = drivetrain(min(P_shaft, p["P_shaft_max"]), soc, p)
    out = dict(dtr)
    out.update(V=V, rho=rho, T_amb=T_amb, q=q, CL=CL, CD0=CD0, CDi=CDi, D=D, L_over_D=CL / (CD0 + CDi),
               P_thrust=D * V, P_induced=D * vi, P_shaft_req=P_shaft, feasible=feasible, v_i=vi)
    return out


def steady_temperatures(p: dict, flt: dict, cooling_factor: float = 1.0):
    """Steady-state lumped temperatures: T_ss = T_amb + Q_gen / hA_eff  (dT/dt = 0)."""
    V = flt["V"]; vslip = V + 2 * flt["v_i"]
    hb = hA_eff(p["hA0_b"], p["hA1_b"] * cooling_factor, p["cool_frac"] * V)
    he = hA_eff(p["hA0_e"], p["hA1_e"] * cooling_factor, p["cool_frac"] * V)
    hm = hA_eff(p["hA0_m"], p["hA1_m"] * cooling_factor, vslip)
    Ta = flt["T_amb"]
    return dict(T_batt=Ta + flt["Q_batt"] / hb, T_esc=Ta + flt["Q_esc"] / he, T_mot=Ta + flt["Q_motor"] / hm,
                hA_b=hb, hA_e=he, hA_m=hm, tau_b=p["mc_batt"] / hb, tau_e=p["mc_esc"] / he, tau_m=p["mc_mot"] / hm)


def performance_summary(p: dict, h: float = 0.0, dT_isa: float = 0.0, usable_soc: float = 0.8) -> dict:
    _, _, rho = isa(h, dT_isa)
    W = p["mass"] * G0
    V_stall = math.sqrt(2 * W / (rho * p["S"] * p["CLmax"]))
    best = None; v_max = None
    V = 1.15 * V_stall
    while V < 45.0:
        f = level_flight(p, V, h, dT_isa)
        if f["feasible"]:
            if best is None or f["P_chem"] < best["P_chem"]:
                best = f
            v_max = V
        V += 0.25
    E_Wh = battery_energy_Wh(p)
    T0 = prop_state(p["P_shaft_max"], p["eta_prof"], 0.0, rho, p["D_prop"])["T"]
    out = dict(mass=p["mass"], W=W, V_stall=V_stall, energy_Wh=E_Wh, T_static=T0, TW=T0 / W,
               P_to_W=p["P_shaft_max"] / p["mass"], cg_mac=p["cg_mac"], static_margin=p["static_margin"],
               wing_loading=p["mass"] / p["S"])
    if best:
        st = steady_temperatures(p, best)
        out.update(V_best_endurance=best["V"], P_chem_cruise=best["P_chem"], L_over_D=best["L_over_D"],
                   endurance_min=usable_soc * E_Wh * 3600 / best["P_chem"] / 60.0,
                   range_km=usable_soc * E_Wh * 3600 / best["P_chem"] * best["V"] / 1000.0,
                   V_max=v_max, T_batt_cruise=st["T_batt"], T_esc_cruise=st["T_esc"], T_mot_cruise=st["T_mot"],
                   cruise=best)
        full = drivetrain(p["P_shaft_max"], 0.9, p)
        Vc = 1.3 * V_stall
        fl = dict(V=Vc, v_i=prop_state(full["P_shaft"], p["eta_prof"], Vc, rho, p["D_prop"])["v_i"],
                  T_amb=isa(h, dT_isa)[0], **full)
        st_full = steady_temperatures(p, fl)
        out.update(T_batt_full=st_full["T_batt"], T_esc_full=st_full["T_esc"], T_mot_full=st_full["T_mot"],
                   I_full=full["I"], tau_batt=st_full["tau_b"], tau_esc=st_full["tau_e"], tau_mot=st_full["tau_m"])
    else:
        out.update(V_best_endurance=None, endurance_min=0.0, range_km=0.0, V_max=None)
    return out
