"""
Capture submission screenshots from a locally running app (streamlit run app.py --server.port 8599
--server.address 127.0.0.1).  Uses headless Google Chrome via Playwright.

    python scripts/screenshots.py [names...]

Every page load starts a fresh session (Beginner mode, default aircraft), so each job sets up what it shows by
clicking the real controls.  A failed job is reported and retried; nothing is faked.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8599"
OUT = Path(__file__).resolve().parents[1] / "submission" / "screenshots"
OUT.mkdir(parents=True, exist_ok=True)
ARGS = ["--use-angle=metal", "--ignore-gpu-blocklist"]


def _find(cls: str) -> str:
    return (f"() => {{ const roots=[document, ...[...document.querySelectorAll('*')].filter(e=>e.shadowRoot)"
            f".map(e=>e.shadowRoot)]; for (const r of roots){{ const h=r.querySelector('{cls}'); if(h) return h; }}"
            f" return null; }}")


H = _find(".at-root")      # flight simulator root
LAB = _find(".lab")        # lab rig root


async def nap(pg, s):
    for _ in range(max(1, int(s / 0.4))):
        await asyncio.sleep(0.4)
        await asyncio.wait_for(pg.evaluate("1"), 5)


async def wait_text(pg, text, s=20):
    for _ in range(int(s / 0.5)):
        if await pg.get_by_text(text, exact=False).count():
            return True
        await asyncio.sleep(0.5)
    raise TimeoutError(f"text not shown: {text}")


async def key(pg, k, t="keydown"):
    await pg.evaluate(f"() => {{ const h=({H})(); h.dispatchEvent(new KeyboardEvent('{t}', {{key:'{k}', bubbles:true}})); }}")


async def shot(pg, name, full=False):
    await asyncio.wait_for(pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full), 40)
    print("saved", name, flush=True)


async def scroll_main(pg, dy):
    await pg.mouse.move(700, 500)
    await pg.evaluate(f"""() => {{ const m = document.querySelector('[data-testid=stMain]') || document.scrollingElement;
        m.scrollBy(0, {dy}); }}""")
    await nap(pg, 1.5)


async def simple(pg, url, name, wait=7, scroll=0, full=False):
    await pg.goto(BASE + url, wait_until="domcontentloaded")
    await nap(pg, wait)
    if scroll:
        await scroll_main(pg, scroll)
    await shot(pg, name, full)


# ------------------------------------------------------------------------------------------------ lab
async def open_lab(pg):
    await pg.goto(BASE + "/lab", wait_until="domcontentloaded")
    await wait_text(pg, "CONTROL CONSOLE", 40)
    for _ in range(60):
        if await pg.evaluate(f"() => {{ const h=({LAB})(); return !!(h && h.querySelector('svg')); }}"):
            break
        await asyncio.sleep(0.5)


async def lab_rig(pg):
    """03: the baseline rig paused mid-fill; 19: after a console change (aftercooler 0.70 -> 0.90), what changed."""
    await open_lab(pg)
    await pg.evaluate(f"() => ({LAB})().scrollIntoView({{block:'start'}})")
    await scroll_main(pg, -40)
    # pause the replay mid-fill (scrub bar 0..1000 spans the whole run) so the compressor is shown running
    await pg.evaluate(f"""() => {{ const h=({LAB})(); const sc=h.querySelector('input[type=range]');
        sc.value = 110; sc.dispatchEvent(new Event('input')); }}""")
    await nap(pg, 1.5)
    await shot(pg, "03_lab_animated")
    # one change, 0.70 -> 0.90: drag the thumb (each arrow-key press would be a separate change)
    box = pg.locator('[data-testid="stSlider"]').filter(has_text="Aftercooler fan")
    sl = box.locator("input[type=range]")
    await sl.scroll_into_view_if_needed(); await nap(pg, 0.8)
    th = await sl.locator("xpath=..").bounding_box()
    lo = await box.get_by_text("0.00", exact=True).bounding_box()
    hi = await box.get_by_text("1.00", exact=True).bounding_box()
    x0, x1 = lo["x"], hi["x"] + hi["width"]                       # track ends (min/max labels sit at the ends)
    cx, cy = th["x"] + th["width"] / 2, th["y"] + th["height"] / 2
    await pg.mouse.move(cx, cy); await pg.mouse.down()
    await pg.mouse.move(cx + 0.2 * (x1 - x0), cy, steps=8); await pg.mouse.up()
    await wait_text(pg, "cannot protect the compressor", 20)      # the what-changed explanation is back
    v = await sl.input_value()
    if abs(float(v) - 0.90) > 1e-9:
        raise RuntimeError(f"aftercooler slider ended at {v}, not 0.90")
    await nap(pg, 2)
    await pg.locator(".st-key-lab_changed").scroll_into_view_if_needed(); await nap(pg, 1)
    await shot(pg, "19_lab_what_changed")


async def lab_balance(pg):
    """04: Engineering Details -> Mass & energy balance."""
    await open_lab(pg)
    await pg.get_by_text("Engineering Details", exact=True).first.click()
    await wait_text(pg, "Mass & energy balance")
    await pg.get_by_role("tab", name="Mass & energy balance").click(); await nap(pg, 3)
    await pg.get_by_role("tab", name="Mass & energy balance").scroll_into_view_if_needed()
    await scroll_main(pg, 260)
    await shot(pg, "04_lab_energy_balance")


async def lab_guided(pg):
    """20: a guided experiment (set up -> predict -> make the change -> result)."""
    await open_lab(pg)
    await pg.get_by_text("Guided experiment mode").click()
    await wait_text(pg, "Step 1: set up the rig")
    await pg.get_by_role("button", name="Set up the rig").click()
    await wait_text(pg, "Step 2: predict first")
    await pg.get_by_text("Less energy", exact=True).click()
    await wait_text(pg, "Step 3: change one control")
    await pg.get_by_role("button", name="Make the change for me").click()
    await wait_text(pg, "Your prediction was right")
    await nap(pg, 2)
    await pg.locator(".st-key-lab_exp_box").scroll_into_view_if_needed(); await nap(pg, 1)
    await shot(pg, "20_lab_guided_experiment")


# ------------------------------------------------------------------------------------------------ flight
async def wait_sim(pg):
    for _ in range(80):
        await nap(pg, 0.5)
        if await pg.evaluate(f"() => {{ const h=({H})(); return h ? +h.dataset.frames : 0; }}") > 30:
            return
    raise TimeoutError("flight simulator did not start")


async def flight_and_debrief(pg):
    await pg.goto(BASE + "/flight", wait_until="domcontentloaded")
    await wait_sim(pg)
    await pg.evaluate(f"() => ({H})().scrollIntoView({{block:'start'}})")
    await key(pg, "w"); await nap(pg, 4.5); await key(pg, "w", "keyup")
    await key(pg, "ArrowDown"); await nap(pg, 0.5); await key(pg, "ArrowDown", "keyup")
    await nap(pg, 3)
    await key(pg, "s"); await nap(pg, 1.0); await key(pg, "s", "keyup")
    await key(pg, "ArrowRight"); await nap(pg, 0.5); await key(pg, "ArrowRight", "keyup")
    await nap(pg, 2)
    await shot(pg, "05_flight_chase")
    await key(pg, "t"); await nap(pg, 1.5); await shot(pg, "06_flight_thermal_vision")
    await key(pg, "t"); await key(pg, "x"); await nap(pg, 1.5); await shot(pg, "07_flight_xray")
    await key(pg, "x"); await key(pg, "c"); await nap(pg, 1.5); await shot(pg, "08_flight_cockpit")
    await key(pg, "c"); await key(pg, "c"); await key(pg, "c"); await nap(pg, 2)
    await pg.evaluate(f"() => {{ ({H})().__api.end('Ended for screenshots'); }}")
    await wait_text(pg, "Flight ended", 30)
    await pg.get_by_text("Flight ended", exact=False).first.scroll_into_view_if_needed(); await nap(pg, 1)
    await shot(pg, "09_flight_result")
    await pg.get_by_text("Open the Flight Recorder", exact=False).first.click(timeout=8000)
    await wait_text(pg, "Change one decision", 30)
    await nap(pg, 6); await shot(pg, "10_debrief_replay")
    for tab, nm in (("Temperatures", "11_debrief_thermal"), ("Energy", "12_debrief_energy")):
        await pg.get_by_role("tab", name=tab, exact=True).click(timeout=8000); await nap(pg, 3)
        await scroll_main(pg, 500)
        await shot(pg, nm)
    await pg.get_by_text("Show all engineering tabs", exact=False).first.click(); await nap(pg, 3)
    await pg.get_by_role("tab", name="Validation", exact=True).click(timeout=8000); await nap(pg, 3)
    await scroll_main(pg, 500)
    await shot(pg, "13_debrief_js_vs_python")


async def thermal_inspector(pg):
    """21: Thermal Vision inspector (inspection camera, click the ESC, Explain tab)."""
    await pg.goto(BASE + "/flight", wait_until="domcontentloaded")
    await wait_sim(pg)
    await pg.evaluate(f"() => {{ const h=({H})(); h.scrollIntoView({{block:'start'}}); h.focus(); }}")
    await key(pg, "b"); await key(pg, "b", "keyup")                           # brakes on: stay on the runway
    await key(pg, "w"); await nap(pg, 6); await key(pg, "w", "keyup")        # full-power run-up heats the parts
    for _ in range(3):
        await key(pg, "c"); await key(pg, "c", "keyup")                       # -> inspection camera
    await key(pg, "t"); await key(pg, "t", "keyup"); await nap(pg, 1.5)
    pos = await pg.evaluate(f"() => ({H})().__api.screenPos('esc')")
    await pg.mouse.click(pos["x"], pos["y"]); await nap(pg, 1.0)
    await pg.evaluate(f"() => ({H})().querySelector('[data-k=itabs] [data-t=explain]').click()"); await nap(pg, 1.0)
    await shot(pg, "21_thermal_vision_inspector")


# ------------------------------------------------------------------------------------------------ lessons, demo
async def lesson(pg):
    """22: lesson 1 at the challenge stage, after a real prediction."""
    await pg.goto(BASE + "/learn", wait_until="domcontentloaded")
    await wait_text(pg, "Interactive Lessons", 30); await nap(pg, 2)
    await pg.locator(".st-key-les_go_compress button").click(); await nap(pg, 2)
    await pg.get_by_text("Much hotter than 20 °C").click(); await nap(pg, 0.8)
    await pg.get_by_role("button", name="Lock in my prediction").click(); await nap(pg, 2)
    await pg.get_by_role("button", name="I've tried it: what did we observe? →").click(); await nap(pg, 1.5)
    await pg.get_by_role("button", name="Why does this happen? →").click(); await nap(pg, 1.5)
    await pg.evaluate("document.querySelector('[data-testid=stMain]').scrollTo(0, 0)"); await nap(pg, 1)
    await shot(pg, "22_lesson_explanation")


async def demo(pg):
    """23: Professor Demo Mode, step 3 (Category 6 integrated system) with its live numbers."""
    await pg.goto(BASE + "/demo", wait_until="domcontentloaded")
    await wait_text(pg, "Professor Demo", 30); await nap(pg, 2)
    await pg.locator(".st-key-demo_step").get_by_text("3 Category 6", exact=True).click(); await nap(pg, 3)
    await scroll_main(pg, 380)
    await shot(pg, "23_professor_demo")


JOBS = {
    "home": lambda pg: simple(pg, "/", "01_home", 6),
    "hangar": lambda pg: simple(pg, "/hangar", "02_hangar", 8, scroll=380),
    "lab": lab_rig,
    "lab_balance": lab_balance,
    "lab_guided": lab_guided,
    "flight": flight_and_debrief,
    "thermal": thermal_inspector,
    "missions": lambda pg: simple(pg, "/campaign", "14_missions", 6),
    "investigations": lambda pg: simple(pg, "/investigations", "15_investigations", 8, scroll=650),
    "validation": lambda pg: simple(pg, "/validation", "16_validation", 8),
    "learn": lambda pg: simple(pg, "/learn", "17_learn", 6),
    "tunnel": lambda pg: simple(pg, "/tunnel", "18_wind_tunnel", 7, scroll=300),
    "lesson": lesson,
    "demo": demo,
}


async def run(name):
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        try:
            await asyncio.wait_for(JOBS[name](pg), 180)
            ok = True
        except Exception as e:
            print("FAILED", name, type(e).__name__, str(e)[:160], flush=True)
            ok = False
        if errs:
            print("JS errors", name, errs[:3], flush=True)
        await b.close()
        return ok


async def main(names):
    for n in names:
        for attempt in range(3):
            if await run(n):
                break
            print("retry", n, flush=True)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or list(JOBS)))
