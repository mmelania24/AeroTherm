"""
MY AIRCRAFT (garage): saved aircraft, liveries, named presets, partial-build statistics and part-swap deltas.

One aircraft is "active"; st.session_state.build always mirrors the active aircraft's build, so every screen
(hangar, flight, lab catapult, missions, debrief) uses the aircraft the player built.  All statistics come from
engine.aircraft (build_params / performance_summary / readiness) — nothing here is a separate model.
"""
from __future__ import annotations

import copy
import math
import time
import uuid

from engine.aircraft import build_params, performance_summary, readiness
from engine.constants import G0
from .catalog import CATALOG, SLOTS, DEFAULT_BUILD, BATTERY_POSITIONS, REQUIRED

PART_SLOTS = ["fuselage", "wing", "htail", "vtail", "gear", "motor", "propeller", "battery", "esc", "cooling"]
SLOT_ORDER_BUILD = ["fuselage", "wing", "htail", "vtail", "motor", "battery", "propeller", "esc", "gear", "cooling"]

PAINTS = {"Arctic white": "#e9edf2", "Graphite": "#3a4250", "USC cardinal": "#990000", "Trojan gold": "#ffcc00",
          "Racing red": "#d7263d", "Cyan": "#38c6f4", "Navy": "#1b3a6b", "Safety orange": "#ff7a1a",
          "Forest green": "#2e7d4f", "Sky blue": "#7fb8e6", "Violet": "#7b5cd6", "Black": "#15181d"}
STRIPES = {"none": "No stripes", "single": "Single cheat line", "twin": "Twin racing stripes", "chevron": "Nose chevron"}
DECALS = {"none": "None", "bolt": "Lightning bolt", "star": "Star", "wave": "Thermal wave", "cross": "Rescue cross",
          "chevron": "Chevrons", "ring": "Target ring"}

DEFAULT_LIVERY = dict(primary="#e9edf2", secondary="#1b3a6b", accent="#38c6f4", stripes="single", decal="bolt",
                      name="ADT Challenger", number="ADT-01")

EMPTY_BUILD = {s: None for s in PART_SLOTS} | {"payload_kg": 0.0, "battery_pos": "mid"}

# Named starting aircraft.  Every preset is checked by tests/test_garage.py to be flyable and to pass the
# pre-flight checklist, so a beginner never starts from a broken design.
PRESETS = {
    "racer": dict(title="The Racer", role="Speed and checkpoint races",
                  blurb="A 1.3 m sport wing, the 500 W motor and a 6S pack: fast, hot-running, short endurance.",
                  build=dict(DEFAULT_BUILD, wing="wing_sport", motor="mot_pro", propeller="prop_11", battery="bat_6s4000",
                             esc="esc_60", gear="gear_retract", cooling="cool_duct"),
                  livery=dict(primary="#d7263d", secondary="#15181d", accent="#ffcc00", stripes="twin", decal="bolt",
                              name="The Racer", number="RX-7")),
    "voyager": dict(title="The Voyager", role="Endurance and long range",
                    blurb="The high-aspect-ratio 2.0 m wing and a 5000 mAh pack: slow, efficient, long flights.",
                    build=dict(DEFAULT_BUILD, wing="wing_cargo", motor="mot_std", propeller="prop_13", battery="bat_4s5000",
                               esc="esc_60", cooling="cool_scoop"),
                    livery=dict(primary="#7fb8e6", secondary="#e9edf2", accent="#1b3a6b", stripes="single", decal="wave",
                                name="The Voyager", number="VG-22")),
    "workhorse": dict(title="The Workhorse", role="Heavy cargo",
                      blurb="Cargo fuselage, high-lift wing, 500 W motor and the big propeller, carrying 1.5 kg.",
                      build=dict(DEFAULT_BUILD, fuselage="fus_cargo", wing="wing_cargo", motor="mot_pro", propeller="prop_15",
                                 battery="bat_4s5000", esc="esc_80", cooling="cool_duct", payload_kg=1.5),
                      livery=dict(primary="#ff7a1a", secondary="#3a4250", accent="#15181d", stripes="chevron", decal="chevron",
                                  name="The Workhorse", number="WH-15")),
    "rescuer": dict(title="The Rescuer", role="Medical delivery, catapult launch",
                    blurb="A light belly-skid airframe launched by the pneumatic catapult, carrying a 0.5 kg medical kit.",
                    build=dict(DEFAULT_BUILD, gear="gear_skid", motor="mot_std", propeller="prop_13", battery="bat_4s3300",
                               esc="esc_60", cooling="cool_scoop", payload_kg=0.5),
                    livery=dict(primary="#e9edf2", secondary="#d7263d", accent="#d7263d", stripes="single", decal="cross",
                                name="The Rescuer", number="MED-1")),
    "adt": dict(title="The ADT Challenger", role="All-round trainer",
                blurb="The AeroDesign Team trainer: docile wing, efficient drivetrain, good cooling.",
                build=copy.deepcopy(DEFAULT_BUILD),
                livery=copy.deepcopy(DEFAULT_LIVERY)),
}


# ------------------------------------------------------------------------------------------------ garage state
def new_aircraft(name: str, build: dict, livery: dict | None = None) -> dict:
    lv = dict(DEFAULT_LIVERY, **(livery or {}))
    lv["name"] = name
    return dict(id=uuid.uuid4().hex[:8], name=name, build=copy.deepcopy(build), livery=lv, created=time.time())


def init(ss) -> None:
    """Create the garage on first run, seeded with the ADT Challenger (the phase-1 default build)."""
    if "garage" not in ss:
        first = new_aircraft("ADT Challenger", ss.get("build") or DEFAULT_BUILD, PRESETS["adt"]["livery"])
        ss.garage = [first]
        ss.active_id = first["id"]
    if ss.get("active_id") not in [a["id"] for a in ss.garage]:
        ss.active_id = ss.garage[0]["id"]
    act = active(ss)
    # st.session_state.build is authoritative for the active aircraft (older screens assign ss.build directly)
    if "build" not in ss:
        ss.build = copy.deepcopy(act["build"])
    elif ss.build != act["build"]:
        act["build"] = copy.deepcopy(ss.build)


def active(ss) -> dict:
    for a in ss.garage:
        if a["id"] == ss.active_id:
            return a
    return ss.garage[0]


def activate(ss, aid: str) -> None:
    ss.active_id = aid
    ss.build = copy.deepcopy(active(ss)["build"])


def set_build(ss, build: dict) -> None:
    ss.build = copy.deepcopy(build)
    active(ss)["build"] = copy.deepcopy(build)


def add(ss, name: str, build: dict, livery: dict | None = None, make_active: bool = True) -> dict:
    a = new_aircraft(unique_name(ss, name), build, livery)
    ss.garage.append(a)
    if make_active:
        activate(ss, a["id"])
    return a


def duplicate(ss, aid: str) -> dict:
    src = next(a for a in ss.garage if a["id"] == aid)
    return add(ss, src["name"] + " copy", src["build"], src["livery"], make_active=False)


def remove(ss, aid: str) -> None:
    if len(ss.garage) <= 1:
        raise ValueError("Keep at least one aircraft in the garage.")
    ss.garage = [a for a in ss.garage if a["id"] != aid]
    if ss.active_id == aid:
        activate(ss, ss.garage[0]["id"])


def unique_name(ss, name: str) -> str:
    names = {a["name"] for a in ss.get("garage", [])}
    if name not in names:
        return name
    k = 2
    while f"{name} {k}" in names:
        k += 1
    return f"{name} {k}"


# ------------------------------------------------------------------------------------------------ statistics
def is_complete(build: dict) -> bool:
    return all(build.get(s) for s in REQUIRED)


def completion(build: dict) -> tuple[int, int]:
    req = [s for s in REQUIRED]
    return sum(1 for s in req if build.get(s)), len(req)


def partial_mass(build: dict) -> tuple[float, float | None]:
    """Mass of the installed parts and their CG station (for an incomplete build), from the same stations as the engine."""
    fus = CATALOG["fuselage"].get(build.get("fuselage") or "")
    items = []
    for s in PART_SLOTS:
        pid = build.get(s)
        if not pid:
            continue
        pt = CATALOG[s][pid]
        if s == "battery":
            x = BATTERY_POSITIONS.get(build.get("battery_pos", "mid"), 0.26)
        elif s == "fuselage":
            x = pt["x_cg"]
        elif s == "wing":
            x = (fus["x_le"] if fus else 0.30) + 0.45 * pt["chord"]
        elif s == "propeller":
            x = 0.0
        else:
            x = SLOTS[s][2]
        items.append((pt["mass"], x))
    pay = float(build.get("payload_kg") or 0.0)
    if fus and pay > 0:
        items.append((pay, fus["x_payload"]))
    m = sum(a for a, _ in items)
    return m, (sum(a * x for a, x in items) / m if m > 0 else None)


def stats(build: dict) -> dict:
    """Headline numbers for the hangar panel.  Complete builds use the engine; incomplete ones show what is known."""
    done, total = completion(build)
    out = dict(complete=done == total, done=done, total=total)
    m, xcg = partial_mass(build)
    out.update(mass=m, x_cg=xcg)
    bat = CATALOG["battery"].get(build.get("battery") or "")
    if bat:
        from engine.aircraft import OCV_EMPTY, OCV_FULL
        out["energy_Wh"] = bat["Ns"] * bat["Np"] * bat["C"] * 0.5 * (OCV_EMPTY + OCV_FULL)
    if not out["complete"]:
        return out
    try:
        p = build_params(build)
    except ValueError as e:                       # e.g. payload larger than the fuselage bay
        out.update(complete=False, error=str(e))
        return out
    ps = performance_summary(p)
    chk = readiness(p)
    W = p["mass"] * G0
    out.update(
        mass=p["mass"], x_cg=p["x_cg"], cg_mac=100 * p["cg_mac"], cg_ok=0.15 <= p["cg_mac"] <= 0.35,
        energy_Wh=ps["energy_Wh"], endurance_min=ps.get("endurance_min"), range_km=ps.get("range_km"),
        P_to_W=p["P_shaft_max"] / p["mass"], TW=ps["TW"], V_stall=ps["V_stall"], V_max=ps.get("V_max"),
        V_cruise=(ps.get("cruise") or {}).get("V"), I_full=ps.get("I_full"), I_esc_max=p["I_esc_max"],
        T_batt_full=_c(ps.get("T_batt_full")), T_esc_full=_c(ps.get("T_esc_full")), T_mot_full=_c(ps.get("T_mot_full")),
        T_lim_b=p["T_lim_b"], T_lim_e=p["T_lim_e"], T_lim_m=p["T_lim_m"],
        # headline thermal margin = steady cruise (what a normal flight approaches); full-throttle steady state is a
        # worst case that short climbs never reach (time constants tau = mc/hA of minutes), kept as a detail
        T_batt_cruise=_c(ps.get("T_batt_cruise")), T_esc_cruise=_c(ps.get("T_esc_cruise")), T_mot_cruise=_c(ps.get("T_mot_cruise")),
        thermal_margin=_margin(p, ps, "cruise"), thermal_margin_full=_margin(p, ps, "full"),
        tau_min=min(v for v in (ps.get("tau_batt"), ps.get("tau_esc"), ps.get("tau_mot")) if v) / 60 if ps.get("tau_esc") else None,
        weight_N=W, checks=[dict(item=c[0], ok=bool(c[1]), why=c[2]) for c in chk], ready=all(c[1] for c in chk),
    )
    return out


def _c(T):
    return None if T is None else T - 273.15


def _margin(p, ps, which):
    m = [p[lim] - _c(ps.get(f"T_{c}_{which}")) for c, lim in (("batt", "T_lim_b"), ("esc", "T_lim_e"), ("mot", "T_lim_m"))
         if ps.get(f"T_{c}_{which}") is not None]
    return min(m) if m else None


# which stats a part swap is judged on, with the direction that counts as "better"
DELTA_KEYS = [("mass", "Mass", "kg", -1, 3), ("endurance_min", "Endurance", "min", +1, 1), ("V_stall", "Stall speed", "m/s", -1, 1),
              ("P_to_W", "Power/weight", "W/kg", +1, 0), ("V_max", "Top speed", "m/s", +1, 1),
              ("thermal_margin", "Cruise thermal margin", "K", +1, 0), ("energy_Wh", "Battery energy", "Wh", +1, 0)]


def swap_deltas(build: dict, slot: str, pid: str | None) -> dict:
    """Stats after installing pid in slot, and the change from the current build (real recalculation)."""
    nb = dict(build)
    nb[slot] = pid
    if slot == "fuselage" and pid:
        nb["payload_kg"] = min(float(nb.get("payload_kg") or 0.0), CATALOG["fuselage"][pid]["payload_max"])
    a, b = stats(build), stats(nb)
    rows = []
    for k, label, unit, better, dec in DELTA_KEYS:
        va, vb = a.get(k), b.get(k)
        if vb is None or (isinstance(vb, float) and not math.isfinite(vb)):
            continue
        d = None if va is None else vb - va
        good = None if d is None or abs(d) < 10 ** (-dec) / 2 else (d * better > 0)
        rows.append(dict(key=k, label=label, unit=unit, after=vb, delta=d, good=good, dec=dec))
    return dict(after=b, rows=rows, ready_after=b.get("ready"))


def compatibility(build: dict, slot: str, pid: str) -> list[str]:
    """Plain-language compatibility notes for a part (only facts the model uses)."""
    pt = CATALOG[slot][pid]
    notes = []
    if slot == "gear" and pt.get("skid"):
        notes.append("Needs the pneumatic catapult: it cannot take off from the runway.")
    if slot == "fuselage":
        pay = float(build.get("payload_kg") or 0.0)
        if pay > pt["payload_max"]:
            notes.append(f"Payload would be reduced to its {pt['payload_max']} kg bay limit.")
    if slot in ("motor", "esc", "battery") and is_complete(dict(build, **{slot: pid})):
        s = stats(dict(build, **{slot: pid}))
        if s.get("I_full") and s.get("I_esc_max") and s["I_full"] > s["I_esc_max"]:
            notes.append(f"Full-throttle current {s['I_full']:.0f} A exceeds the {s['I_esc_max']:.0f} A ESC rating.")
    return notes


# ------------------------------------------------------------------------------------------------ 3D geometry spec
def geometry(build: dict, livery: dict | None = None) -> dict:
    """Compact description used by the shared Three.js aircraft model (menu, hangar, flight)."""
    g = {"livery": dict(DEFAULT_LIVERY, **(livery or {})), "battery_pos": build.get("battery_pos", "mid"),
         "payload": float(build.get("payload_kg") or 0.0)}
    for s in PART_SLOTS:
        pid = build.get(s)
        if not pid:
            g[s] = None
            continue
        pt = CATALOG[s][pid]
        d = {"id": pid}
        if s == "fuselage":
            d.update(kind="cargo" if "cargo" in pid else "trainer")
        elif s == "wing":
            d.update(span=pt["span"], chord=pt["chord"])
        elif s == "gear":
            d.update(kind="skid" if pt["skid"] else ("retract" if pt["retract"] else "tri"))
        elif s == "motor":
            d.update(P=pt["P_max"])
        elif s == "propeller":
            d.update(D=pt["D"])
        elif s == "battery":
            d.update(mass=pt["mass"], Ns=pt["Ns"])
        elif s == "esc":
            d.update(I=pt["I_max"])
        elif s == "cooling":
            d.update(kind={"cool_none": "none", "cool_scoop": "scoop", "cool_duct": "duct"}[pid])
        g[s] = d
    return g


def preset_check(key: str) -> tuple[bool, str]:
    b = PRESETS[key]["build"]
    try:
        p = build_params(b)
    except Exception as e:  # pragma: no cover - reported by the test
        return False, str(e)
    bad = [c[0] for c in readiness(p) if not c[1]]
    return (not bad), "; ".join(bad)
