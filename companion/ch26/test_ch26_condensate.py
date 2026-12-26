"""Chapter 26: every relation against a hand value, another route or an opened source."""
import math

import pytest

import ch26_condensate as c
import steam
from bookdata import read


def D(key):
    return read("design", key)


def test_project_values_reproduced():
    p, room, di = D("generator_pressure"), D("room_temperature"), D("steam_main_inside_diameter") / 1000
    for name in ("main", "branch"):
        m = c.pipe_mass(di, 0.0267, D(f"steam_{name}_length"), D("steel_density"))
        w = c.warm_up_condensate(m, D("steel_heat_capacity"), room, p)
        assert w == pytest.approx(D(f"steam_{name}_warm_up_condensate"), rel=1e-3)
    q = D("steam_main_heat_loss_per_metre")
    total = c.running_condensate(q, D("steam_main_length"), p) + 5 * c.running_condensate(q, D("steam_branch_length"), p)
    assert total == pytest.approx(D("steam_line_condensate"), rel=1e-3)


def test_early_condensate_two_steps_by_hand():
    s = steam.saturated(p=800)
    dt = (s.t - 22) / 2
    hand = sum(10 * .5 * dt / (s.hg - steam.saturated(t=22 + dt * (i + .5)).hf) for i in (0, 1))
    assert c.warm_up_condensate_early(10, .5, 22, 800, steps=2) == pytest.approx(hand)
    assert c.warm_up_condensate_early(10, .5, 22, 800) < c.warm_up_condensate(10, .5, 22, 800)


def test_flash_against_throttling_of_the_steam_module():
    r = steam.throttle(800, 90.75, chi1=0)
    assert c.flash_fraction(800, 90.75) == pytest.approx(r.chi, rel=1e-9)


def test_void_fraction_limits():
    assert c.void_fraction(1, 960, .54) == 1
    assert c.void_fraction(.5, 1000, 1000) == pytest.approx(.5)
    # one kilogram of mixture: volume of the vapour / whole volume
    x, rl, rv = .14, 960.5, .539
    assert c.void_fraction(x, rl, rv) == pytest.approx((x / rv) / (x / rv + (1 - x) / rl))
    assert c.mixture_density(x, rl, rv) == pytest.approx(c.void_fraction(x, rl, rv) * rv + (1 - c.void_fraction(x, rl, rv)) * rl)


@pytest.mark.parametrize("psig,inch,lb", [(15, 1 / 8, 13.7), (100, 1 / 16, 13.2), (100, 1 / 8, 52.8), (150, 1 / 8, 75.8),
                                          (150, 1 / 4, 303), (300, 1 / 4, 579)])
def test_steam_loss_against_the_doe_table(psig, inch, lb):
    q = c.equilibrium_flow(inch * .0254, .72, (psig + 14.696) * 6.894757, 101.325, liquid=False)
    assert q == pytest.approx(lb * .45359237, rel=.05)


def test_equilibrium_is_below_flow_without_flashing():
    for p in (200, 400, 800):
        assert c.equilibrium_flow(.002, .6, p, 90.75) < c.liquid_flow(.002, .6, 1 / steam.saturated(p=p).vf, p - 90.75)


def test_orifice_and_flow_are_inverse():
    d = c.orifice_diameter(11.27, .6, 958, 6.58)
    assert c.liquid_flow(d, .6, 958, 6.58) == pytest.approx(11.27)


def test_segment_half_and_full():
    a, wet, top = c.segment(.05, .1)
    assert (a, wet, top) == pytest.approx((math.pi * .01 / 8, math.pi * .05, .1))


def test_drainage_depth_balances_weight_and_wall_drag():
    rl, mu = 897, 1.6e-4
    y, u, share, re = c.drainage_depth(2.008, .0225, .01, rl, mu)
    a, wet, _ = c.segment(y, .0225)
    assert rl * u * a * 3600 == pytest.approx(2.008, rel=1e-4)
    assert 64 / re * rl * u * u / 8 * wet == pytest.approx(rl * 9.80665 * .01 * a, rel=1e-3)      # laminar


def test_wedge_is_half_section_times_length():
    assert c.wedge_volume(.0225, .01) == pytest.approx(math.pi / 8 * .0225 ** 3 / .01, rel=1e-4)


def test_float_by_hand():
    # 1 litre float without mass, water 1000 kg/m3, arm 1, seat of 1 cm2: 9.80665 N / 1e-4 m2 = 98.07 kPa
    assert c.float_largest_pressure(1e-3, 0, 1, math.sqrt(4e-4 / math.pi), 1000) == pytest.approx(98.0665, rel=1e-6)


def test_joukowsky_example_of_the_doe_handbook():
    dp = c.joukowsky(62.4 * 16.018463, 4780 * .3048, 10 * .3048)          # 764 psi in the end, 120 at the start
    assert dp / 6.894757 == pytest.approx(644, rel=.005)


def test_slug_formula_against_newton_step_by_step():
    for f in (0.0, .02, .05):
        assert c.slug_velocity(500, 1000, .4, .7, .03, f) == pytest.approx(
            c.slug_velocity_in_time(500, 1000, .4, .7, .03, f, dt=2e-6)[0], rel=2e-3)


def test_slug_against_the_example_of_the_report():
    v = c.slug_velocity(101.325, 999.55, 1.2192, 1.2192, .04572, 0)       # NUREG/CR-6519, appendix A: 46.7 ft/s
    assert v / .3048 == pytest.approx(46.7, rel=.005)
    assert c.joukowsky(999.55, 4000 * .3048, v, .5) / 6.894757 == pytest.approx(1256, rel=.01)


def test_insulation_heat_against_the_steady_loss_and_the_stored_heat():
    r1, r2, k = .01335, .05335, .045
    per_second = (c.insulation_heat(r1, r2, k, 80, 840, 148.4, 40000, False, 20) - c.insulation_heat(r1, r2, k, 80, 840, 148.4, 30000, False, 20)) / 1e4
    steady = 148.4 * 2 * math.pi / (math.log(r2 / r1) / k + 1 / (10 * r2))
    assert per_second == pytest.approx(steady, rel=1e-3)
    # early on, the wall sees a thick layer: heat = 2 k T sqrt(t / (pi a)) per area, a little more for a cylinder
    a, t = k / 80 / 840, 20
    flat = 2 * k * 148.4 * math.sqrt(t / math.pi / a) * 2 * math.pi * r1
    assert flat < c.insulation_heat(r1, r2, k, 80, 840, 148.4, t, False, 200) < 1.25 * flat


def test_head_for_flow_is_the_inverse_of_the_orifice():
    assert c.head_for_flow(c.liquid_flow(.002, .6, 958, 958 * 9.80665 * .7 / 1000), .002, .6, 958) == pytest.approx(.7)


def test_running_shortage():
    assert c.largest_shortage([60, 120, 120, 0, 120], 60) == pytest.approx(2)
    assert c.largest_shortage([50] * 5, 60) == 0


def test_impulse_equals_momentum():
    rho, w, u, ls, a = 998, 700, 35, .63, 4e-4
    assert c.joukowsky(rho, w, u, .5) * 1000 * a * 2 * ls / w == pytest.approx(rho * a * ls * u)


def test_two_phase_limits():
    one = c.homogeneous_drop(100, 1e-12, .0279, 40, 960, .54, 2.9e-4)[0]
    lm, pl, pv = c.lockhart_martinelli_drop(100, 1e-12, .0279, 40, 960, .54, 2.9e-4, 1.2e-5, 20)
    assert lm == pytest.approx(one, rel=1e-3) and pv < 1e-9


def test_quench_balance():
    w = c.quench_water(2, 467.1, 60, 26)
    mix = (2 * 467.1 + w * steam.liquid(101.325, 26).h) / (2 + w)
    assert mix == pytest.approx(steam.liquid(101.325, 60).h)
