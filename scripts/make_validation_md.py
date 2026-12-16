"""Generate docs/VALIDATION.md from a live run of the validation suite (numbers are never typed by hand)."""
from __future__ import annotations

import json
import time
from pathlib import Path

import engine.validation as v

ROOT = Path(__file__).resolve().parents[1]


def fmt(x):
    if isinstance(x, bool) or x is None:
        return str(x)
    try:
        x = float(x)
    except (TypeError, ValueError):
        return str(x)
    return f"{x:.6g}"


def main():
    t0 = time.perf_counter()
    rows = v.run_all()
    dt = time.perf_counter() - t0
    npass = sum(r["passed"] for r in rows)
    out = ["# AEROTHERM — Validation Report", "",
           f"*Generated automatically by `scripts/make_validation_md.py` from a live run of `engine.validation.run_all()` "
           f"({npass}/{len(rows)} checks passed, {dt:.1f} s).*", "",
           "## Tolerance policy", "", (v.__doc__ or "").strip(), "", "## Results by category", ""]
    cats = []
    for r in rows:
        if r["category"] not in cats:
            cats.append(r["category"])
    for c in cats:
        out += [f"### {c}", "", "| Check | Expected | Calculated | Tolerance | Pass | Kind |", "|---|---|---|---|---|---|"]
        for r in rows:
            if r["category"] == c:
                out.append(f"| {r['name']} | {fmt(r['expected'])} {r.get('units') or ''} | {fmt(r['calculated'])} | "
                           f"{fmt(r['tol'])} ({r['tol_type']}) | {'✅' if r['passed'] else '❌'} | {r['kind']} |")
        out.append("")
    out += ["### Explanations", ""]
    for r in rows:
        out.append(f"- **{r['name']}** — {r['explanation']}")
    mv = ROOT / "investigations" / "results" / "mission_verification.json"
    if mv.exists():
        d = json.loads(mv.read_text())
        out += ["", "## Mission achievability (scripted flights replayed through the browser path)", "",
                "| Mission | Plan | Success | Score | Time [s] | Replay identical |", "|---|---|---|---|---|---|"]
        for r in d["flight"]:
            out.append(f"| {r['mission']} | {r['plan']} | {r['success']} | {r['score']} | {r['t']} | {r['replay_identical']} |")
        out += ["", f"Mission 2 strategy sweep: {d['lab_success']} of {d['lab_total']} strategies succeed."]
    (ROOT / "docs" / "VALIDATION.md").write_text("\n".join(out) + "\n")
    print(f"wrote docs/VALIDATION.md ({npass}/{len(rows)})")


if __name__ == "__main__":
    main()
