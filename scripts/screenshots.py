"""
Capture submission screenshots from a locally running app (streamlit run app.py --server.port 8599).
Uses headless Google Chrome via Playwright.  Run:  python scripts/screenshots.py [names...]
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
H = """() => { const roots=[document, ...[...document.querySelectorAll('*')].filter(e=>e.shadowRoot).map(e=>e.shadowRoot)];
  for (const r of roots){ const h=r.querySelector('.at-root'); if(h && h.__api) return h; } return null; }"""


async def nap(pg, s):
    for _ in range(int(s / 0.4)):
        await asyncio.sleep(0.4)
        await asyncio.wait_for(pg.evaluate("1"), 5)


async def key(pg, k, t="keydown"):
    await pg.evaluate(f"() => {{ const h=({H})(); h.dispatchEvent(new KeyboardEvent('{t}', {{key:'{k}', bubbles:true}})); }}")


async def click_text(pg, text):
    await pg.get_by_text(text, exact=False).first.click(timeout=8000)


async def shot(pg, name, full=False):
    await asyncio.wait_for(pg.screenshot(path=str(OUT / f"{name}.png"), full_page=full), 40)
    print("saved", name, flush=True)


async def scroll_main(pg, dy):
    await pg.mouse.move(700, 500)
    await pg.evaluate(f"""() => {{ const m = document.querySelector('[data-testid=stMain]') || document.scrollingElement;
        m.scrollBy(0, {dy}); }}""")
    await nap(pg, 1.5)


async def simple(pg, url, name, wait=7, scroll=0, full=False, tab=None):
    await pg.goto(BASE + url, wait_until="domcontentloaded")
    await nap(pg, wait)
    if tab:
        await pg.get_by_role("tab", name=tab).click(timeout=8000); await nap(pg, 3)
    if scroll:
        await scroll_main(pg, scroll)
    await shot(pg, name, full)


async def flight_and_debrief(pg):
    await pg.goto(BASE + "/flight", wait_until="domcontentloaded")
    for _ in range(40):
        await nap(pg, 0.5)
        if await pg.evaluate(f"() => {{ const h=({H})(); return h ? +h.dataset.frames : 0; }}") > 30:
            break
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
    for _ in range(30):
        await nap(pg, 1)
        if "Flight ended" in await pg.evaluate("() => document.body.innerText"):
            break
    await pg.get_by_text("Flight ended", exact=False).first.scroll_into_view_if_needed(); await nap(pg, 1)
    await shot(pg, "09_flight_result")
    await click_text(pg, "Open the Flight Recorder")
    await nap(pg, 8); await shot(pg, "10_debrief_replay")
    for tab, nm in (("Thermal history", "11_debrief_thermal"), ("Energy ledger (1st law)", "12_debrief_energy"),
                    ("Validation", "13_debrief_js_vs_python")):
        try:
            await pg.get_by_role("tab", name=tab).click(timeout=8000); await nap(pg, 3)
            await scroll_main(pg, 500)
            await shot(pg, nm)
        except Exception as e:  # headless renderer stalls are intermittent; report, don't hide
            print("FAILED", nm, type(e).__name__, flush=True)


JOBS = {
    "home": lambda pg: simple(pg, "/", "01_home", 6),
    "hangar": lambda pg: simple(pg, "/hangar", "02_hangar", 8, scroll=380),
    "lab": lambda pg: simple(pg, "/lab", "03_lab_animated", 9, scroll=1180),
    "lab_balance": lambda pg: simple(pg, "/lab", "04_lab_energy_balance", 8, tab="Energy & mass balance", scroll=1250),
    "flight": flight_and_debrief,
    "missions": lambda pg: simple(pg, "/missions", "14_missions", 5),
    "investigations": lambda pg: simple(pg, "/investigations", "15_investigations", 8, scroll=650),
    "validation": lambda pg: simple(pg, "/validation", "16_validation", 8),
    "learn": lambda pg: simple(pg, "/learn", "17_learn", 6),
    "tunnel": lambda pg: simple(pg, "/tunnel", "18_wind_tunnel", 7, scroll=300),
}


async def run(name):
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True, args=ARGS)
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        try:
            await asyncio.wait_for(JOBS[name](pg), 150)
            ok = True
        except Exception as e:
            print("FAILED", name, type(e).__name__, str(e)[:120], flush=True)
            ok = False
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
