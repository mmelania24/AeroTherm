"""
Physical constants and working-fluid properties used everywhere in AEROTHERM.

UNIT POLICY: every engine function works in SI *base* units
    pressure  Pa      temperature  K      energy  J      power  W
    mass      kg      volume       m^3    time    s      length m
Conversions to the course's working units (kPa, kJ, kW, degC) happen only in
the user interface (see viz/format.py).

AIR PROPERTIES: Borgnakke & Sonntag, *Fundamentals of Thermodynamics*,
Table A.5 (ideal-gas properties at 25 degC), exactly the values printed on the
AME 310 cheat sheet:
    R = 0.287 kJ/kg.K, Cp0 = 1.004 kJ/kg.K, Cv0 = 0.717 kJ/kg.K, k = 1.400
Note Cp0 - Cv0 = 0.287 = R, so the set is internally consistent.

SIGN CONVENTION (AME 310 / Borgnakke):
    Q > 0  heat transferred INTO the system / control volume
    W > 0  work done BY the system (work out).  A compressor therefore has W < 0.
"""

R_AIR = 287.0          # J/(kg.K)   gas constant of air (Table A.5)
CP_AIR = 1004.0        # J/(kg.K)   constant-pressure specific heat (Table A.5)
CV_AIR = 717.0         # J/(kg.K)   constant-volume specific heat (Table A.5)
K_AIR = CP_AIR / CV_AIR  # = 1.40028 (Table A.5 lists 1.400)

# Standard reference / dead state used for exergy (25 degC, 1 atm)
T_REF = 298.15         # K
P_REF = 101_325.0      # Pa

G0 = 9.80665           # m/s^2 standard gravity

# International Standard Atmosphere (troposphere), U.S. Standard Atmosphere 1976
ISA_T0 = 288.15        # K   sea-level temperature
ISA_P0 = 101_325.0     # Pa  sea-level pressure
ISA_LAPSE = 0.0065     # K/m temperature lapse rate in the troposphere
ISA_EXP = G0 / (R_AIR * ISA_LAPSE)  # hydrostatic exponent g/(R L) ~= 5.2559

KELVIN_OFFSET = 273.15
