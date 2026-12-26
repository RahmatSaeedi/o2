import math

import numpy as np
from scipy.optimize import least_squares, minimize

from ch03 import ch03_energy as E
from ch03 import ch03_plant as P
from ch03 import ch03_tank as T


FREE = [0, 1, 2, 3, 5, 6, 8, 9, 10]


def test_concentrate_by_hand():
    # 100 g/m3 in, pure permeate, 400 g/m3 out: a quarter of the feed
    assert math.isclose(P.concentrate_from_salt(8, 100, 0, 400), 2)
    v = P.concentrate_from_salt(12.1, 100, 3, 326)
    assert math.isclose(12.1 * 100, (12.1 - v) * 3 + v * 326)          # chloride closes


def test_only_one_fault_closes_the_chloride_balance():
    _, rows = P.faults()
    ratio = [abs(i - o) / P.salt_u(f, p, c) for _, f, p, c, i, o in rows]
    assert ratio[0] < 1 and min(ratio[1:]) > 4


def test_reconcile_one_against_a_search():
    vals, us, sg = [10.3, 6.0, 4.0], [.2, .1, .05], [1, -1, -1]
    _, _, new = P.reconcile_one(vals, us, sg)
    best = minimize(lambda q: ((q[0] + q[1] - 10.3) / .2) ** 2 + ((q[0] - 6) / .1) ** 2
                    + ((q[1] - 4) / .05) ** 2, [6, 4], tol=1e-14).x
    assert np.allclose(new, [best.sum(), *best], atol=1e-6)


def test_reconcile_all_with_the_balances_solved_first():
    """Second route: nine free values, the other five explicit; no multipliers."""
    x, u, z, q = P.reconcile_all()
    assert np.abs(P.constraints(z)).max() < 1e-7
    hs, hb, hg, hk = P.enthalpies()

    def misfit(k):
        vf, vc, vr, vg, cf, cp, mk, mb, el = x[FREE] + k * u[FREE]
        vp, ms = vf - vc, vg + mk - mb
        full = [vf, vc, vr, vg, vp - vr - vg, cf, cp, (vf * cf - vp * cp) / vc, mk, mb, el,
                el + vg * hg + mk * hk - ms * hs - mb * hb]
        return (np.array(full) - x) / u

    r = least_squares(misfit, np.zeros(9), xtol=1e-12, ftol=1e-12)
    assert abs(2 * r.cost - q) < 1e-6
    assert np.allclose(x + r.fun * u, z[:12], rtol=1e-5)


def test_energy_table_closes():
    _, _, z, _ = P.reconcile_all()
    e = P.energy_table(z[3], z[8], z[13], z[9], z[11])
    assert math.isclose(e["steam"] + e["blowdown"] + e["loss"] - e["returned"], z[10], rel_tol=1e-9)


def test_tank_level_and_mixing():
    v = T.contents(1.0, [1, 0, 1], [0, .5, 2])
    assert v == [1.0, 2.0, 1.5, .5]
    c, dt = 50.0, .001                                   # small steps in time, no exponential
    for _ in range(10000):
        c += dt * .425 * (3 - c) / 3.0
    assert abs(c - T.concentration(10, 3.0, .425, 50, 3)) < .01


def test_stages_keep_water_and_chloride():
    p1, c1, cc1, p2, c2, cc2, y = T.stages(.5, .4, 100, .02, .03)
    assert math.isclose(p1 + p2 + c2, 1) and math.isclose(y, .7)
    assert math.isclose(c2 * cc2, 100 * .98 * .97)


def test_chamber_between_two_bounds():
    k, s = E.CHAMBER, E.steam.saturated(p=400)
    hi = E.condensate(s.hg, E.steam.saturated(t=134).hf, **k)[0]
    lo = E.condensate(s.hg, E.steam.liquid(400, 20).h, **k)[0]
    assert lo < E.condensate_in_steps(s.hg, **k) < hi
    # every step at the outlet temperature of the upper limit must give the upper limit again
    assert abs(E.condensate_in_steps(s.hg, **k, t_out=134) - hi) < .01
    # both transient balances solved together, with the vapour growing during the heating
    assert abs(E.condensate_by_ode(s.hg, **k) - E.condensate_in_steps(s.hg, **k)) < .05
    # hand: 360 kg x 0.5 x 114 = 20520 kJ over about 2163 kJ/kg
    assert abs(hi - (20520 + 1800 - 195) / (2738.1 - 563.5)) < .01


def test_many_corrections_have_the_printed_form():
    """delta_i = u_i^2 sum_j lambda_j a_ji, and the same sum is zero for permeate and steam."""
    x, u, z, _ = P.reconcile_all()
    a = np.array([(P.constraints(z + h) - P.constraints(z - h)) / 2e-3 for h in np.eye(14) * 1e-3]).T
    want = np.concatenate([(z[:12] - x) / u ** 2, [0, 0]])
    scale = np.concatenate([u, [1, 1]])                       # compare in units of u
    lam = np.linalg.lstsq((a * scale).T, want * scale, rcond=None)[0]
    assert np.abs((a.T @ lam - want) * scale).max() < 1e-6


def test_pump_by_hand():
    power, inside, total = E.pump(3.6, 1000, .5)         # 1 L/s against 1 MPa: 1 kW useful
    assert math.isclose(power, 2) and math.isclose(total, 2 / 4.18) and math.isclose(inside, 1 / 4.18)
