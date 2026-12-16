"""
SOLVER WORK BUDGET: a hard upper bound on the time and memory of every ODE solve.

Why this exists. With dense output switched on, an adaptive solver stores one interpolant per accepted step. If a
problem becomes extremely stiff or non-smooth, the step size can collapse and the solver crawls. One example is the
orifice law, whose slope is infinite as the upstream and downstream pressures equalise; the catapult with a very large
launch valve hits this. The solver then keeps storing interpolants until the machine runs out of memory.
During development, an unattended run of exactly that case grew one Python process to more than 40 GB.

`budgeted(f, max_evals, what)` wraps a right-hand side so that the solve is aborted with a clear SolverWorkLimit
error after `max_evals` evaluations. Normal runs use a small fraction of the budget (measured values are noted where
each budget is set), so results are unchanged; only runaway cases are stopped.
"""
from __future__ import annotations


class SolverWorkLimit(RuntimeError):
    """Raised when an ODE solve exceeds its evaluation budget (the inputs make the model too stiff to integrate)."""


def budgeted(f, max_evals: int, what: str, counter: list | None = None):
    """Return f wrapped with an evaluation counter. Pass a shared one-element list as `counter` to share one budget
    across several solves (e.g. the segments of a fill)."""
    n = counter if counter is not None else [0]

    def g(t, y):
        n[0] += 1
        if n[0] > max_evals:
            raise SolverWorkLimit(
                f"{what}: the ODE solver was stopped after {max_evals:,} right-hand-side evaluations because the "
                "inputs make the model too stiff to integrate in reasonable time and memory. Try less extreme values.")
        return f(t, y)

    g.count = n
    return g
