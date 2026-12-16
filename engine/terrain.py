"""
PROCEDURAL WORLD (shared with the browser — components/flight/world.js implements the identical
height function so ground contact in the Python replay matches the live flight).

Coordinates: x = east (m), y = up (m), z = SOUTH (m)  (right-handed, matches Three.js).
Heading psi is measured clockwise from north, so the forward vector at zero pitch is
(sin psi, 0, -cos psi).
Runway: centred on x = 0, from z = 0 (south threshold) to z = -300 (north end), 18 m wide, height 0.
Water: wherever the terrain height is below 0 (lakes).
"""
from __future__ import annotations

import math

AIRPORT = dict(cx=0.0, cz=-150.0, r_flat=230.0, r_blend=420.0)
RUNWAY = dict(x0=-9.0, x1=9.0, z0=-300.0, z1=0.0)


def _smoothstep(e0, e1, x):
    t = min(max((x - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def height(x: float, z: float) -> float:
    hills = (14.0 * math.sin(x * 0.0061 + 1.3) * math.cos(z * 0.0047 + 0.4)
             + 7.0 * math.sin(x * 0.013 + z * 0.011) + 4.0 * math.cos(z * 0.023 - x * 0.017) + 16.0)
    mountain = (260.0 * math.exp(-((x + 900.0) ** 2 + (z + 1500.0) ** 2) / (2 * 350.0 ** 2))
                + 170.0 * math.exp(-((x + 350.0) ** 2 + (z + 1950.0) ** 2) / (2 * 260.0 ** 2)))
    lake = -38.0 * math.exp(-((x - 650.0) ** 2 + (z + 650.0) ** 2) / (2 * 170.0 ** 2))
    d = math.hypot(x - AIRPORT["cx"], (z - AIRPORT["cz"]) * 0.8)
    w = _smoothstep(AIRPORT["r_flat"], AIRPORT["r_blend"], d)
    return w * (hills + lake) + mountain


def on_runway(x: float, z: float) -> bool:
    return RUNWAY["x0"] <= x <= RUNWAY["x1"] and RUNWAY["z0"] <= z <= RUNWAY["z1"]
