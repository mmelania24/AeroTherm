"""
Shared UI helpers for the phase-2 game interface.

* Beginner / Engineering mode: one simulation, two presentations.  Switching never touches the aircraft, the lab
  results or a running flight — it only changes what is shown.
* Show Me the Math: a persistent switch (top bar).  Engineering mode always shows the math.
* page_header(): every screen states one objective ("What am I doing?").
* Tutorial: the ten-step first assignment, driven by real session state (a step completes only when the player
  actually did it), skippable and replayable.
"""
from __future__ import annotations

import streamlit as st

ss = st.session_state


# ------------------------------------------------------------------------------------------------ modes
def mode() -> str:
    return ss.get("mode", "beginner")


def set_mode(m: str) -> None:
    """Switch Beginner/Engineering from code (keeps the top-bar control in step)."""
    ss.mode = m
    ss.mode_seg = "Engineering" if m == "engineering" else "Beginner"


def eng() -> bool:
    return mode() == "engineering"


def math_on() -> bool:
    return eng() or bool(ss.get("show_math", False))


def say(beginner: str, engineering: str | None = None) -> None:
    """Plain language in Beginner mode; the engineering wording (if given) in Engineering mode."""
    st.markdown(engineering if (eng() and engineering) else beginner)


def eng_only(fn=None):
    """Run fn (render engineering detail) only in Engineering mode; in Beginner mode offer it in an expander."""
    if eng():
        fn()
    else:
        with st.expander("Engineering details (optional)"):
            fn()


def page_header(title: str, objective: str, eng_note: str | None = None, icon: str = "") -> None:
    st.markdown(f'<div class="at-ph"><div class="at-ph-t">{icon + " " if icon else ""}{title}</div>'
                f'<div class="at-ph-o"><span>OBJECTIVE</span>{objective}</div></div>', unsafe_allow_html=True)
    if eng_note and eng():
        st.caption(eng_note)


def next_step(text: str, page_key: str | None = None, label: str = "Next") -> None:
    """'What next?' strip at the end of a screen."""
    c1, c2 = st.columns([5, 1.3])
    c1.markdown(f'<div class="at-next"><span>NEXT</span>{text}</div>', unsafe_allow_html=True)
    if page_key:
        c2.page_link(ss["_pages"][page_key], label=label, icon=":material/arrow_forward:")


def callout(kind: str, title: str, body: str) -> None:
    """kind: what | changed | why | next | tip | warn"""
    st.markdown(f'<div class="at-co at-co-{kind}"><b>{title}</b><div>{body}</div></div>', unsafe_allow_html=True)


def require_complete_build(what: str = "this screen", stop: bool = True) -> bool:
    """Screens that need a flyable aircraft: explain what is missing and link to the Hangar instead of crashing.
    Returns True when the active build is complete; otherwise shows the message and (by default) stops the page."""
    from game import garage
    from game.catalog import SLOTS
    if garage.is_complete(ss.build):
        return True
    missing = [SLOTS[s][0] for s in garage.REQUIRED if not ss.build.get(s)]
    callout("warn", "Your aircraft is not finished yet",
            f"{what.capitalize()} needs a complete aircraft. Still missing: <b>{', '.join(missing)}</b>. "
            "Finish it in the Hangar, or pick a different aircraft in My Aircraft.")
    c1, c2, _ = st.columns([1, 1, 3])
    c1.page_link(ss["_pages"]["hangar"], label="Go to the Hangar", icon=":material/construction:")
    c2.page_link(ss["_pages"]["garage"], label="My Aircraft", icon=":material/flight:")
    if stop:
        st.stop()
    return False


# ------------------------------------------------------------------------------------------------ tutorial
# (id, title, instruction, page key where it happens, completion test on session state)
TUTORIAL = [
    ("fuselage", "Install the fuselage", "In the Hangar, choose <b>Build From Scratch</b>, then drag (or tap Install on) a "
     "<b>fuselage</b> from the inventory onto the glowing platform.", "hangar", lambda: bool(ss.build.get("fuselage"))),
    ("wing", "Attach the wings", "Pick a <b>wing</b> from the Airframe tab. Watch the stall speed appear once the aircraft "
     "is complete: a bigger wing flies slower.", "hangar", lambda: bool(ss.build.get("wing"))),
    ("motor", "Mount a motor", "Open the <b>Power</b> tab and install a <b>motor</b>. Its efficiency decides how much electrical "
     "power turns into heat.", "hangar", lambda: bool(ss.build.get("motor"))),
    ("battery", "Install a battery", "Install a <b>battery</b>. Higher voltage means less current for the same power, and "
     "therefore less I²R heating.", "hangar", lambda: bool(ss.build.get("battery"))),
    ("propeller", "Fit a propeller", "Fit a <b>propeller</b> on the nose. A larger disk accelerates more air more gently.",
     "hangar", lambda: bool(ss.build.get("propeller"))),
    ("rest", "Finish the aircraft", "Install the remaining parts: <b>tail surfaces, ESC and landing gear</b> (cooling is "
     "optional). The progress bar reaches 100 %.", "hangar",
     lambda: all(ss.build.get(s) for s in ("htail", "vtail", "esc", "gear"))),
    ("check", "Check the performance", "Read the right-hand panel: mass, balance (CG), stall speed and the pre-flight checks. "
     "Press <b>Run pre-flight check</b>.", "hangar", lambda: bool(ss.get("tut_checked"))),
    ("prep", "Prepare for flight", "Open <b>Free Flight</b> (or Mission 1). Read the briefing, then click the simulator "
     "so it receives the keyboard.", "flight", lambda: bool(ss.get("tut_flight_open"))),
    ("fly", "Complete the first flight", "Throttle up with <b>W</b>, lift off with the <b>DOWN arrow</b> near 1.3 × stall speed, "
     "fly a circuit, land, and press <b>End flight</b>.", "flight",
     lambda: _flights_since_start() > 0 or bool(ss.get("tut_fly_skipped"))),
    ("review", "Review your energy use", "Open the <b>Debrief</b>: see where the battery's energy went and why each part "
     "warmed up.", "debrief", lambda: bool(ss.get("tut_debrief_seen"))),
]

INTRO = ("Welcome to AeroTherm. You're the newest engineer on an aircraft design team. Your first assignment is to build "
         "an aircraft and complete its first flight.")


def tutorial_active() -> bool:
    return bool(ss.get("tutorial_on", False))


def tutorial_step() -> int:
    """Index of the first unfinished step (steps are checked against the real session state)."""
    for i, s in enumerate(TUTORIAL):
        if not s[4]():
            return i
    return len(TUTORIAL)


def _flights_since_start() -> int:
    ids = [f["id"] for f in ss.get("flights", [])]
    return sum(1 for i in ids if i > ss.get("tut_last_flight_id", 0))


def start_tutorial() -> None:
    """Begin (or replay) the first assignment with a fresh, empty aircraft in the garage."""
    from game import garage
    ss.tutorial_on = True
    ss.tutorial_seen = True
    for k in ("tut_checked", "tut_flight_open", "tut_debrief_seen", "tut_fly_skipped"):
        ss.pop(k, None)
    fl = ss.get("flights", [])
    ss.tut_last_flight_id = fl[-1]["id"] if fl else 0
    garage.add(ss, "My First Aircraft", garage.EMPTY_BUILD, dict(garage.DEFAULT_LIVERY, number="NEW-01"))
    ss.hangar_mode = "scratch"


def tutorial_banner(page_key: str) -> None:
    """One step at a time: shows the current step, where to do it, and Skip / Hide controls."""
    if not tutorial_active():
        return
    i = tutorial_step()
    if i >= len(TUTORIAL):
        st.markdown('<div class="at-tut done"><span>FIRST ASSIGNMENT COMPLETE</span>You built an aircraft, flew it and '
                    'reviewed its energy. The campaign is open.</div>', unsafe_allow_html=True)
        if st.button("Close the tutorial", key="tut_close"):
            ss.tutorial_on = False
            st.rerun()
        return
    sid, title, text, where, _ = TUTORIAL[i]
    here = where == page_key
    bar = "".join(f'<i class="{"d" if j < i else ("c" if j == i else "")}"></i>' for j in range(len(TUTORIAL)))
    st.markdown(f'<div class="at-tut"><div class="at-tut-bar">{bar}</div><span>STEP {i + 1} OF {len(TUTORIAL)} · {title.upper()}</span>'
                f'{text}</div>', unsafe_allow_html=True)
    c1, c2, c3, _ = st.columns([1.6, 1.2, 1.4, 4])
    if not here:
        c1.page_link(ss["_pages"][where], label=f"Go to {PAGE_NAMES.get(where, where)}", icon=":material/arrow_forward:")
    if c2.button("Skip step", key=f"tut_skip_{sid}", help="Mark this step as done and move on."):
        _skip(sid)
        st.rerun()
    if c3.button("Hide tutorial", key="tut_hide", help="You can replay it any time from Help."):
        ss.tutorial_on = False
        st.rerun()


def _skip(sid: str) -> None:
    import copy
    from game.catalog import DEFAULT_BUILD
    from game import garage
    if sid in ("fuselage", "wing", "motor", "battery", "propeller", "rest"):
        b = dict(ss.build)
        slots = {"fuselage": ["fuselage"], "wing": ["wing"], "motor": ["motor"], "battery": ["battery"],
                 "propeller": ["propeller"], "rest": ["htail", "vtail", "esc", "gear", "cooling"]}[sid]
        for s in slots:
            if not b.get(s):
                b[s] = DEFAULT_BUILD[s]
        garage.set_build(ss, copy.deepcopy(b))
    elif sid == "check":
        ss.tut_checked = True
    elif sid == "prep":
        ss.tut_flight_open = True
    elif sid == "fly":
        ss.tut_fly_skipped = True          # no flight record is invented; the step is simply marked as skipped
    elif sid == "review":
        ss.tut_debrief_seen = True



# ------------------------------------------------------------------------------------------------ help text
PAGE_NAMES = {"home": "Main Menu", "campaign": "Campaign", "hangar": "Hangar", "flight": "Free Flight", "learn": "Lessons",
              "lab": "Experiment Lab", "garage": "My Aircraft", "engineering": "Engineering Center", "debrief": "Debrief",
              "settings": "Settings", "tunnel": "Wind Tunnel", "compare": "Comparison", "investigations": "Investigations",
              "validation": "Validation", "demo": "Professor Demo", "docs": "Engineering Documents",
              "learn_ref": "Course Reference"}

HELP = {
    "home": "Pick where to go. New here? Start the tutorial: it walks you through building and flying your first aircraft.",
    "campaign": "Missions are flown with your active aircraft. Read the briefing, check the objectives, then press Fly mission.",
    "hangar": "Choose Build From Scratch or Customize a Preset. Select a part to see what it does and how it would change your "
              "aircraft, then drag it onto the glowing slot or press Install. Click an installed part to remove or replace it.",
    "flight": "Click the simulator first so it gets the keyboard. W/S throttle, arrows pitch and roll, A/D rudder, T Thermal "
              "Vision, P or Esc pause, R restart, H full control list.",
    "learn": "Each lesson is a small experiment: predict, run it, observe, understand, then try the challenge.",
    "lab": "The compressor fills the tank through the aftercooler. Change one setting, run it, and watch the gauges. "
           "Engineering Details shows every balance.",
    "garage": "All your saved aircraft. Make one active to fly it, or duplicate, rename and compare designs.",
    "engineering": "Detailed models, investigations, validation, comparisons and documentation for engineers and graders.",
    "debrief": "Your flight summary first, then where the energy went and what limited you. Try 'Change one decision' to "
               "re-run the same flight with a different part.",
}


def help_text(page_key: str) -> str:
    return HELP.get(page_key, "Use Home to return to the main menu and Back to go to the previous screen.")
