"""
COMPONENT CATALOG for the Aircraft Hangar.

Every number here is a REPRESENTATIVE design value for a 1.3-2.0 m span electric RC aircraft
(the class flown by collegiate design teams).  They are modelling inputs chosen to be physically
plausible — not measurements of a specific commercial product — and are labelled as such in the UI.

Positions x are measured aft from the propeller plane (m) and are used for the centre-of-gravity
calculation.  Each component lists the thermodynamic principle it demonstrates.
"""
from __future__ import annotations

SLOTS = {
    # slot id: (label, required, x position used for CG [m], svg anchor x, y)
    "propeller": ("Propeller", True, 0.00),
    "motor": ("Motor mount", True, 0.06),
    "esc": ("ESC bay", True, 0.20),
    "battery": ("Battery bay", True, None),  # position chosen by the battery_pos setting
    "cooling": ("Cooling inlet", False, 0.14),
    "fuselage": ("Fuselage", True, None),
    "wing": ("Wing saddle", True, None),
    "htail": ("Horizontal stabilizer", True, 1.10),
    "vtail": ("Vertical stabilizer", True, 1.12),
    "gear": ("Landing gear", True, 0.40),
    "payload": ("Payload bay", False, None),
}

CATALOG = {
    "fuselage": {
        "fus_trainer": dict(name="Trainer fuselage", mass=0.62, CD0=0.012, payload_max=1.0, x_cg=0.48, x_le=0.30,
                            x_payload=0.40, airframe="Electric RC",
                            purpose="Primary structure that carries every load and houses the drivetrain.",
                            thermo="Encloses the battery/ESC: its internal airflow sets the convective cooling (h A).",
                            pros="Light, low drag", cons="Small payload bay (1.0 kg)"),
        "fus_cargo": dict(name="Cargo fuselage", mass=0.85, CD0=0.016, payload_max=2.5, x_cg=0.56, x_le=0.32,
                          x_payload=0.44, airframe="RC Cargo",
                          purpose="Wide-body fuselage with a large payload bay for cargo missions.",
                          thermo="More frontal area -> more drag -> more electrical energy per km.",
                          pros="2.5 kg payload bay", cons="Heavier, more drag"),
    },
    "wing": {
        "wing_sport": dict(name="Sport wing 1.3 m", span=1.30, chord=0.23, mass=0.36, CLmax=1.15, CD0=0.008, e=0.78,
                           purpose="Generates lift L = 1/2 rho V^2 S C_L.",
                           thermo="Induced drag C_Di = C_L^2/(pi e AR) sets how much power is needed to stay aloft.",
                           pros="Fast, light", cons="High stall speed"),
        "wing_trainer": dict(name="Trainer wing 1.6 m", span=1.60, chord=0.26, mass=0.52, CLmax=1.30, CD0=0.009, e=0.80,
                             purpose="Generates lift with gentle stall behaviour.",
                             thermo="Larger area S -> lower C_L at a given speed -> less induced drag power.",
                             pros="Docile, efficient", cons="Moderate payload"),
        "wing_cargo": dict(name="High-lift wing 2.0 m", span=2.00, chord=0.30, mass=0.78, CLmax=1.55, CD0=0.010, e=0.82,
                           purpose="Large high-lift wing for heavy payloads and short take-off.",
                           thermo="Lowest power required per kg of payload at low speed (high aspect ratio).",
                           pros="Lifts heavy payloads", cons="Heaviest, slower"),
    },
    "htail": {"htail_std": dict(name="Horizontal stabilizer", mass=0.06, CD0=0.002,
                                purpose="Provides pitch stability and carries the elevator.",
                                thermo="(Aerodynamic) — sets the neutral point used in the CG check.",
                                pros="Required for stable flight", cons="Adds drag")},
    "vtail": {"vtail_std": dict(name="Vertical stabilizer", mass=0.04, CD0=0.001,
                                purpose="Provides yaw stability and carries the rudder.",
                                thermo="(Aerodynamic) — weathervane stability against sideslip.",
                                pros="Required", cons="Adds drag")},
    "gear": {
        "gear_tri": dict(name="Fixed tricycle gear", mass=0.16, CD0=0.008, CD0_up=0.008, retract=False, skid=False,
                         purpose="Supports the aircraft for runway take-off and landing.",
                         thermo="Parasite drag adds to the power the battery must supply.",
                         pros="Simple, robust", cons="Permanent drag"),
        "gear_retract": dict(name="Retractable gear", mass=0.26, CD0=0.008, CD0_up=0.001, retract=True, skid=False,
                             purpose="Gear that retracts in flight (G key).",
                             thermo="Raising the gear cuts drag power by ~15% in cruise.",
                             pros="Low cruise drag", cons="Heavier; land with gear down!"),
        "gear_skid": dict(name="Belly skid (catapult launch)", mass=0.05, CD0=0.002, CD0_up=0.002, retract=False, skid=True,
                          purpose="Light skid for catapult launch and belly landings.",
                          thermo="Needs the pneumatic catapult: the charged air tank supplies the take-off energy.",
                          pros="Lightest, lowest drag", cons="Cannot take off from the runway"),
    },
    "motor": {
        "mot_eco": dict(name="Economy outrunner 250 W", P_max=250.0, eta=0.78, mass=0.20, c=500.0, hA0=0.25, hA1=1.0,
                        T_limit=120.0,
                        purpose="Converts electrical power into shaft power.",
                        thermo="Q_motor = (1 - eta) P_in: 22% of its input becomes heat.",
                        pros="Cheap, light", cons="Runs hot (eta = 0.78)"),
        "mot_std": dict(name="Standard outrunner 350 W", P_max=350.0, eta=0.85, mass=0.24, c=500.0, hA0=0.25, hA1=1.0,
                        T_limit=120.0,
                        purpose="Converts electrical power into shaft power.",
                        thermo="Q_motor = (1 - eta) P_in: 15% of its input becomes heat.",
                        pros="Balanced", cons="—"),
        "mot_pro": dict(name="Premium outrunner 500 W", P_max=500.0, eta=0.90, mass=0.29, c=500.0, hA0=0.25, hA1=1.0,
                        T_limit=120.0,
                        purpose="High-efficiency motor with more power.",
                        thermo="Only 10% of the input becomes heat — but more power means more total heat at full throttle.",
                        pros="Efficient, powerful", cons="Heaviest motor"),
    },
    "propeller": {
        "prop_11": dict(name="11 x 7 propeller", D=0.279, mass=0.03, eta_prof=0.82,
                        purpose="Accelerates air backwards to produce thrust (momentum theory).",
                        thermo="Shaft work becomes slipstream kinetic energy: W = m_dot (V_e^2 - V^2)/2.",
                        pros="Low profile losses", cons="Small disk -> high induced loss"),
        "prop_13": dict(name="13 x 8 propeller", D=0.330, mass=0.04, eta_prof=0.80,
                        purpose="Accelerates air backwards to produce thrust.",
                        thermo="Larger disk area A moves more air more slowly: lower induced (KE) loss.",
                        pros="Good static thrust", cons="—"),
        "prop_15": dict(name="15 x 8 propeller", D=0.381, mass=0.05, eta_prof=0.78,
                        purpose="Large slow propeller for heavy-lift take-off.",
                        thermo="Largest disk -> best static thrust per watt (T0 = (2 rho A P^2)^(1/3)).",
                        pros="Best static thrust", cons="Highest profile losses"),
    },
    "battery": {
        "bat_3s2200": dict(name="3S 2200 mAh LiPo", Ns=3, Np=1, C=2.2, R_cell=0.010, mass=0.19, c=1000.0,
                           hA0=0.15, hA1=0.35, T_limit=60.0,
                           purpose="Stores chemical energy and delivers electrical power.",
                           thermo="Joule heating Q = I^2 R_pack; low voltage -> high current for the same power.",
                           pros="Light", cons="Small energy, high current"),
        "bat_4s3300": dict(name="4S 3300 mAh LiPo", Ns=4, Np=1, C=3.3, R_cell=0.007, mass=0.36, c=1000.0,
                           hA0=0.15, hA1=0.35, T_limit=60.0,
                           purpose="Stores chemical energy and delivers electrical power.",
                           thermo="Higher voltage -> lower current -> much less I^2 R heating.",
                           pros="Balanced", cons="—"),
        "bat_4s5000": dict(name="4S 5000 mAh LiPo", Ns=4, Np=1, C=5.0, R_cell=0.005, mass=0.52, c=1000.0,
                           hA0=0.15, hA1=0.35, T_limit=60.0,
                           purpose="High-capacity pack for endurance.",
                           thermo="More stored energy but more mass to carry -> more power required.",
                           pros="Long endurance", cons="Heavy"),
        "bat_6s4000": dict(name="6S 4000 mAh LiPo", Ns=6, Np=1, C=4.0, R_cell=0.006, mass=0.62, c=1000.0,
                           hA0=0.15, hA1=0.35, T_limit=60.0,
                           purpose="High-voltage pack for maximum power.",
                           thermo="Highest voltage: lowest current and battery heating at a given power.",
                           pros="Most energy, cool running", cons="Heaviest"),
    },
    "esc": {
        "esc_40": dict(name="40 A ESC", eta=0.95, mass=0.045, I_max=40.0, c=900.0, hA0=0.15, hA1=0.35, T_limit=100.0,
                       purpose="Switches battery current to drive the motor (throttle control).",
                       thermo="Switching/conduction losses: Q_esc = (1 - eta_esc) P_in.",
                       pros="Light", cons="Can over-current with big motors"),
        "esc_60": dict(name="60 A ESC", eta=0.96, mass=0.065, I_max=60.0, c=900.0, hA0=0.15, hA1=0.35, T_limit=100.0,
                       purpose="Switches battery current to drive the motor.",
                       thermo="Q_esc = (1 - eta_esc) P_in.",
                       pros="Balanced", cons="—"),
        "esc_80": dict(name="80 A ESC", eta=0.97, mass=0.090, I_max=80.0, c=900.0, hA0=0.18, hA1=0.40, T_limit=100.0,
                       purpose="High-current controller with a larger heat sink.",
                       thermo="Lower loss fraction and a bigger heat sink (higher hA).",
                       pros="Cool running", cons="Heavier"),
    },
    "cooling": {
        "cool_none": dict(name="No cooling inlet", mass=0.0, CD0=0.0, cool_frac=0.10, esc_boost=1.0,
                          purpose="Sealed fuselage: only leakage air cools the battery and ESC.",
                          thermo="Low internal air speed -> low h -> components run hot.",
                          pros="No drag penalty", cons="Poor cooling"),
        "cool_scoop": dict(name="NACA cooling scoop", mass=0.02, CD0=0.002, cool_frac=0.35, esc_boost=1.0,
                           purpose="Ducts ram air through the fuselage over the battery and ESC.",
                           thermo="Raises internal air speed -> raises h (Nu ~ Re^0.8) -> lower temperatures.",
                           pros="Good cooling", cons="Small drag penalty"),
        "cool_duct": dict(name="Ducted heat sink", mass=0.06, CD0=0.004, cool_frac=0.60, esc_boost=1.8,
                          purpose="Ducted inlet + finned heat sink on the ESC.",
                          thermo="Fins add area A, so h A rises for the ESC; strongest cooling.",
                          pros="Best cooling", cons="Most drag and mass"),
    },
}

DEFAULT_BUILD = {
    "fuselage": "fus_trainer", "wing": "wing_trainer", "htail": "htail_std", "vtail": "vtail_std",
    "gear": "gear_tri", "motor": "mot_eco", "propeller": "prop_13", "battery": "bat_4s3300",
    "esc": "esc_60", "cooling": "cool_scoop", "payload_kg": 0.0, "battery_pos": "mid",
}

BATTERY_POSITIONS = {"fwd": 0.16, "mid": 0.26, "aft": 0.36}

REQUIRED = [s for s, v in SLOTS.items() if v[1]]


def part(slot: str, pid: str | None) -> dict | None:
    if pid is None:
        return None
    return CATALOG[slot].get(pid)
