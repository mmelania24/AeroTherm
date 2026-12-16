"""
Regenerate every investigation table (CSV) and figure (PNG, 200 dpi) plus the mission verification.
Run from the project root:   PYTHONPATH=. python investigations/run_all.py
Outputs: investigations/results/
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from investigations.studies import META, RUNNERS  # noqa: E402

OUT = Path(__file__).parent / "results"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"figure.dpi": 200, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})


def fig(ax_specs, df, x, name, title, xlabel):
    n = len(ax_specs)
    f, axs = plt.subplots(1, n, figsize=(3.3 * n, 2.8))
    axs = [axs] if n == 1 else axs
    for ax, ys in zip(axs, ax_specs):
        for y in ys:
            ax.plot(df[x], df[y], marker="o", ms=3, label=y)
        ax.set_xlabel(xlabel); ax.set_ylabel(ys[0] if len(ys) == 1 else "")
        if len(ys) > 1:
            ax.legend(fontsize=7)
    f.suptitle(title, fontsize=10)
    f.tight_layout()
    f.savefig(OUT / f"{name}.png")
    plt.close(f)


def main():
    summary = {}
    for k, run in RUNNERS.items():
        res, obs = run()
        summary[k] = dict(title=META[k]["title"], observations=obs)
        if k == 5:
            da, db = res
            da.to_csv(OUT / "inv5a_fixed_duration.csv", index=False); db.to_csv(OUT / "inv5b_fixed_target.csv", index=False)
            fig([["P at 30 s [kPa]"], ["T at 30 s [°C]"], ["m stored [g]"]], da, "eps", "inv5a", "Inv 5a: aftercooler ε, fixed 30 s fill", "ε")
            fig([["t_fill [s]"], ["m stored [g]"], ["P at 180 s [kPa]"]], db, "eps", "inv5b", "Inv 5b: aftercooler ε, fixed 800 kPa target", "ε")
            continue
        res.to_csv(OUT / f"inv{k}.csv", index=False)
        if k == 1:
            fig([["T2,max [°C]"], ["W_elec [kJ]"], ["eta_II"]], res, "P_cut [kPa]", "inv1", META[k]["title"], "cut-off pressure [kPa]")
        elif k == 2:
            fig([["T2,max [°C]"], ["W_elec [kJ]"], ["eta_II"]], res, "eta_s", "inv2", META[k]["title"], "isentropic efficiency η_s")
        elif k == 3:
            fig([["T at cut-off [°C]"], ["m stored [g]"], ["P at 180 s [kPa]"]], res, "hA [W/K]", "inv3", META[k]["title"], "hA [W/K]")
        elif k == 4:
            f, axs = plt.subplots(1, 2, figsize=(6.6, 2.8))
            for p0 in sorted(res["P0 [kPa]"].unique()):
                s = res[res["P0 [kPa]"] == p0]
                axs[0].plot(s["m_dot [g/s]"], s["t_fill [s]"], marker="o", ms=3, label=f"P0 = {p0:.0f} kPa")
                axs[1].plot(s["m_dot [g/s]"], s["T_tank,max [°C]"], marker="o", ms=3, label=f"P0 = {p0:.0f} kPa")
            axs[0].set_ylabel("t_fill [s]"); axs[1].set_ylabel("T_tank,max [°C]")
            for a in axs:
                a.set_xlabel("ṁ [g/s]"); a.legend(fontsize=7)
            f.suptitle(META[k]["title"], fontsize=10); f.tight_layout(); f.savefig(OUT / "inv4.png"); plt.close(f)
        elif k == 6:
            fig([["V_stall [m/s]"], ["P_chem cruise [W]"], ["endurance [min]"]], res, "payload [kg]", "inv6", META[k]["title"], "payload [kg]")
        elif k == 7:
            f, axs = plt.subplots(1, 2, figsize=(6.6, 2.8))
            for c in res.cooling.unique():
                s = res[res.cooling == c]
                axs[0].plot(s["ISA dT [K]"], s["T_ESC [°C]"], marker="o", ms=3, label=c)
                axs[1].plot(s["ISA dT [K]"], s["T_motor [°C]"], marker="o", ms=3, label=c)
            axs[0].axhline(float(res["ESC limit [°C]"].iloc[0]), color="r", ls="--", lw=1, label="ESC limit")
            axs[0].set_ylabel("steady T_ESC [°C]"); axs[1].set_ylabel("steady T_motor [°C]")
            for a in axs:
                a.set_xlabel("ISA ΔT [K]"); a.legend(fontsize=7)
            f.suptitle(META[k]["title"], fontsize=10); f.tight_layout(); f.savefig(OUT / "inv7.png"); plt.close(f)
        elif k == 8:
            fig([["time to 100 m [s]"], ["E_chem [kJ]"], ["I [A]"]], res, "throttle", "inv8", META[k]["title"], "climb throttle")
        print(f"Investigation {k} done")
    (OUT / "observations.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False))
    # mission verification
    from investigations.verify_missions import run_flight_plans, run_lab_sweep
    rows = run_flight_plans(verbose=False)
    ok, tot = run_lab_sweep(verbose=False)
    (OUT / "mission_verification.json").write_text(json.dumps(dict(flight=rows, lab_success=len(ok), lab_total=tot,
                                                                   lab_best=sorted(ok, key=lambda r: -r[4])[:5]), indent=2, default=float))
    print("Mission verification done")


if __name__ == "__main__":
    main()
