"""Invalid inputs must raise clear errors; physical limits and edge cases must behave sensibly."""
import math

import numpy as np
import pytest

from engine.compressor import compressor, volumetric_efficiency
from engine.heat_exchanger import aftercooler
from engine.valves import throttle, orifice_mass_flow, critical_pressure_ratio
from engine.tank_system import FillConfig, simulate_fill, time_to_pressure
from engine.launcher import LaunchConfig, simulate_launch
from engine.atmosphere import isa
from engine.aircraft import build_params, readiness, performance_summary, level_flight
from engine.electric import battery_current
from game.catalog import DEFAULT_BUILD


@pytest.mark.parametrize("kw", [dict(eta_s=0.0), dict(eta_s=1.2), dict(eta_s=-0.5)])
def test_compressor_rejects_bad_efficiency(kw):
    with pytest.raises(ValueError):
        compressor(100e3, 300, 500e3, 1.0, **kw)


def test_compressor_rejects_nonabsolute_inputs():
    with pytest.raises(ValueError):
        compressor(-100e3, 300, 500e3, 1.0)
    with pytest.raises(ValueError):
        compressor(100e3, 0.0, 500e3, 1.0)


def test_compressor_ratio_below_one_is_bypass():
    c = compressor(200e3, 300, 150e3, 1.0)
    assert not c.compressing and c.r == 1.0 and abs(c.W_dot) < 1e-12


def test_volumetric_efficiency_drops_with_ratio():
    ev = volumetric_efficiency(np.array([1, 4, 8]), 0.05)
    assert ev[0] == pytest.approx(1.0) and ev[0] > ev[1] > ev[2] >= 0


def test_aftercooler_limits():
    assert aftercooler(500, 300, 1, 0.0).T3 == pytest.approx(500)
    assert aftercooler(500, 300, 1, 1.0).T3 == pytest.approx(300)
    with pytest.raises(ValueError):
        aftercooler(500, 300, 1, 1.5)


def test_throttle_isenthalpic_and_irreversible():
    r = throttle(800e3, 300, 100e3)
    assert r["T_e"] == 300 and r["s_gen_per_kg"] > 0
    with pytest.raises(ValueError):
        throttle(100e3, 300, 800e3)


def test_orifice_choking():
    assert critical_pressure_ratio(1.4) == pytest.approx(0.5283, abs=1e-4)
    m1 = orifice_mass_flow(800e3, 300, 100e3, 1e-5)
    m2 = orifice_mass_flow(800e3, 300, 50e3, 1e-5)
    assert m1 == pytest.approx(m2)                    # choked: independent of back pressure
    assert orifice_mass_flow(100e3, 300, 100e3, 1e-5) == pytest.approx(0.0)
    assert orifice_mass_flow(100e3, 300, 200e3, 1e-5) < 0  # reverse flow


@pytest.mark.parametrize("bad", [dict(V_tank=0), dict(eta_s=0), dict(eps_ac=2), dict(hA=-1), dict(m_dot_rated=-1),
                                 dict(T0_tank=-5), dict(t_end=0)])
def test_fill_rejects_invalid(bad):
    with pytest.raises(ValueError):
        simulate_fill(FillConfig(**bad))


def test_fill_warns_when_cutoff_below_initial():
    r = simulate_fill(FillConfig(P0_tank=900e3, P_cutoff=800e3, t_end=20))
    assert any("will not run" in w for w in r.warnings)
    assert r.summary["mass_added"] == pytest.approx(0.0)


def test_fill_reaches_target_and_time_to_pressure():
    r = simulate_fill(FillConfig(P_cutoff=700e3, t_end=120))
    assert r.summary["P_max"] == pytest.approx(700e3, rel=1e-6)
    t7 = time_to_pressure(r, 700e3)
    assert t7 == pytest.approx(r.summary["t_cutoff"], rel=1e-3)


def test_heat_loss_lowers_pressure_after_fill():
    hot = simulate_fill(FillConfig(hA=0.0, P_cutoff=700e3, t_end=200))
    cool = simulate_fill(FillConfig(hA=3.0, P_cutoff=700e3, t_end=200))
    assert cool.summary["P_final"] < hot.summary["P_final"]


def test_launch_needs_pressure():
    r = simulate_launch(LaunchConfig(P_tank=100e3))
    assert not r.ok and r.v_launch == 0.0


def test_launch_speed_increases_with_pressure():
    v = [simulate_launch(LaunchConfig(P_tank=P)).v_launch for P in (400e3, 600e3, 800e3)]
    assert v[0] < v[1] < v[2]


def test_isa_bounds():
    with pytest.raises(ValueError):
        isa(20000)


def test_battery_power_limit():
    I, P, lim = battery_current(1e6, 16.0, 0.03)
    assert lim and I == pytest.approx(16 / 0.06) and P == pytest.approx(16 ** 2 / (4 * 0.03))


def test_build_requires_parts_and_payload_limits():
    b = dict(DEFAULT_BUILD); b.pop("wing")
    with pytest.raises(ValueError):
        build_params(b)
    with pytest.raises(ValueError):
        build_params(dict(DEFAULT_BUILD, payload_kg=5.0))


def test_default_build_is_airworthy():
    p = build_params(DEFAULT_BUILD)
    assert all(ok for _, ok, _ in readiness(p))
    s = performance_summary(p)
    assert s["V_stall"] < s["V_best_endurance"] < s["V_max"]


def test_payload_increases_power_required():
    light = level_flight(build_params(DEFAULT_BUILD), 14.0)
    heavy = level_flight(build_params(dict(DEFAULT_BUILD, payload_kg=1.0)), 14.0)
    assert heavy["P_chem"] > light["P_chem"]


def test_hot_day_reduces_density():
    assert isa(0, 20)[2] < isa(0, 0)[2] < isa(0, -20)[2]


# ---- regression tests for the overnight memory incident (docs/INCIDENT_MEMORY.md) --------------------------------
def test_solver_budget_stops_runaway():
    from engine.solver_guard import budgeted, SolverWorkLimit
    g = budgeted(lambda t, y: y, 10, "test")
    with pytest.raises(SolverWorkLimit):
        for _ in range(11):
            g(0.0, 1.0)


def test_orifice_regularised_near_equal_pressures():
    from engine.valves import X_LIN
    edge = 800e3 * (1 - X_LIN)
    inside, at_edge = orifice_mass_flow(800e3, 300, edge + 1.0, 1e-5), orifice_mass_flow(800e3, 300, edge, 1e-5)
    assert 0 < inside < at_edge                       # monotone and continuous at the band edge
    assert orifice_mass_flow(800e3, 300, edge - 1.0, 1e-5) == pytest.approx(at_edge, rel=1e-3)


@pytest.mark.parametrize("cda,vdead", [(5e-4, 1e-7), (1e-3, 1e-7)])
def test_launch_configs_that_once_ran_away_now_finish(cda, vdead):
    import time
    from engine.launcher import LaunchConfig, simulate_launch
    t0 = time.time()
    L = simulate_launch(LaunchConfig(CdA_valve=cda, F_fric=0.0, theta_deg=0.0, V_dead=vdead))
    assert L.ok and time.time() - t0 < 5.0


def test_low_pressure_launch_reports_stop_instead_of_hanging():
    from engine.launcher import LaunchConfig, simulate_launch
    L = simulate_launch(LaunchConfig(P_tank=150e3, bore=0.032, CdA_valve=200e-6, stroke=4.0, theta_deg=0, m_aircraft=1.0))
    assert not L.ok and "stopped" in L.message


def test_fill_stops_at_temperature_floor_instead_of_negative_kelvin():
    from engine.tank_system import FillConfig, simulate_fill, T_FLOOR
    r = simulate_fill(FillConfig(V_tank=0.0005, hA=0.0, Q_ext=-200.0, t_fill_max=0.0, t_end=180.0))
    assert r.data["T"].min() >= T_FLOOR - 1e-6 and any("fell to" in w for w in r.warnings)


def test_large_vent_long_run_finishes():
    from engine.tank_system import FillConfig, simulate_fill
    r = simulate_fill(FillConfig(V_tank=0.0005, CdA_vent=50e-6, t_vent_open=0.0, t_end=7200.0))
    assert abs(r.summary["P_final"] - 101_325.0) < 50.0
