"""Second routes for the relations of chapter 6."""
import math

import ch06_flow as F
from ch06_results import nikuradse


def test_viscosity_against_the_check_table_of_the_release():
    for T, rho, mu in ((298.15, 998, 889.735100), (373.15, 1000, 307.883622), (433.15, 1, 14.538324),
                       (433.15, 1000, 217.685358), (873.15, 100, 35.802262)):      # Table 4 of the release
        assert abs(F.viscosity(T, rho) * 1e6 - mu) < 5.1e-7                        # half its last digit


def test_poiseuille_from_the_force_balance_in_thin_rings():
    """Adds du = -(dP/2 mu L) r dr from the wall inwards; no closed formula for u."""
    d, L, mu, dp, n = .002, 3.0, 1e-3, 9789.0, 4000
    dr, u, flow = d / 2 / n, 0.0, 0.0
    for i in range(n, 0, -1):
        r = (i - .5) * dr
        u += dp / (2 * mu * L) * r * dr
        flow += (u - dp / (2 * mu * L) * r * dr / 2) * 2 * math.pi * r * dr
    assert math.isclose(flow / F.area(d), dp * d * d / (32 * mu * L), rel_tol=1e-4)
    um = flow / F.area(d)
    assert math.isclose(64 / F.reynolds(1000, um, d, mu), dp * d / L / (1000 * um * um / 2), rel_tol=1e-4)


def test_colebrook_by_bisection():
    for re, rel in ((6e4, .00429), (1e6, 0), (5e3, .03)):
        g = lambda f: 1 / math.sqrt(f) + 2 * math.log10(rel / 3.7 + 2.51 / re / math.sqrt(f))   # noqa: E731
        assert math.isclose(F.friction(re, rel), F.bisect(g, .005, .2), rel_tol=1e-9)


def test_mean_of_the_logarithmic_profile():
    """Mean of ln(y/y0) over the circle is ln(R/y0) - 3/2."""
    n, y0, tot = 200000, 1e-4, 0.0
    for i in range(n):
        r = (i + .5) / n
        tot += math.log((1 - r) / y0) * 2 * r / n
    assert abs(tot - (math.log(1 / y0) - 1.5)) < 1e-4


def test_nikuradse_rows_are_read_correctly():
    """Column 6 of his tables is 1/sqrt(f) - 2 log(r/k): a slip in reading would show."""
    for r in nikuradse():
        f = 10 ** r["log_100f"] / 100
        assert abs(1 / math.sqrt(f) - 2 * math.log10(r["r_over_k"]) - r["check"]) < .03, r


def test_sudden_expansion_momentum_and_energy():
    r, u1, A1, A2 = 1000.0, 2.0, 1.0, 2.5
    u2 = u1 * A1 / A2
    rise = r * u1 * A1 * (u1 - u2) / A2                     # momentum on the control volume
    loss = r * (u1 ** 2 - u2 ** 2) / 2 - rise               # energy
    assert math.isclose(loss, (1 - A1 / A2) ** 2 * r * u1 ** 2 / 2)


def test_operating_point_closed_form_and_order():
    s = F.Line(**F.SMALL)
    v = F.operating(F.Pump(), s)
    k = s.at(v)["loss"] / v ** 2
    assert math.isclose(v, math.sqrt(20 / (.1 + k)), rel_tol=1e-9)
    assert v < F.operating(F.Pump(n=2), s) < 2 * v
    big = F.Line(**F.LARGE)
    assert F.operating(F.Pump(), big) > F.operating(F.Pump(n=2), s)


def test_two_pumps_as_two_separate_pumps():
    s = F.Line(**F.SMALL)
    v = F.operating(F.Pump(n=2), s)
    assert math.isclose(F.Pump().head(v / 2), s.head(v), rel_tol=1e-9)


def test_gas_line_in_short_pieces():
    """Marches dP = -f/d G^2/(2 rho) dx with rho proportional to P."""
    x, n = .2, 100000
    p = 1.0
    for _ in range(n):
        p -= x / n / p
    assert abs(1 - p - F.gas_drop(x)) < 1e-5


def test_npsh_of_boiling_water_is_height_minus_loss():
    for t in (100, 120, 140):
        assert math.isclose(F.npsha(F.p_sat(t), t, 3, .4), 2.6)


def test_gas_line_with_acceleration_in_short_pieces():
    """Marches dP = -(friction) / (1 - rho u^2/P) and stops below the limit of the flow."""
    c = 7.41
    for x in (.1, .3):
        a, n, p = x / c, 200000, 1.0
        for _ in range(n):
            p -= x / n / p / (1 - a / p ** 2)
        assert abs(1 - p - F.gas_drop_full(x, c)) < 2e-5
    assert F.gas_drop_full(F.gas_limit(c) * 1.01, c) is None


def test_flow_at_base_conditions_tells_the_worst_case():
    """The cause of ageing (roughness or bore) hardly changes the relation used in the decision."""
    got = []
    for d in (.052, .050):
        e = F.bisect(lambda q: F.operating(F.Pump(), F.Line(**dict(F.LARGE, d=d, eps=q))) - 11, 1e-6, 3e-3, 50)
        got.append(F.operating(F.Pump(), F.Line(**dict(F.LARGE, d=d, eps=e, lift=14.0), t=5)))
    assert abs(got[0] - got[1]) < .05 and min(got) > 10
