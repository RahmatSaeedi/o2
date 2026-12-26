import math

from ch13 import ch13_results as r
from ch13 import ch13_transport as m
from steam import liquid


def test_osmotic_coefficient_gives_back_table_16():
    for q, phi in ((.001, .988), (.01, .968), (.05, .944), (.1, .933), (.4, .920), (1, .936), (2, .984), (6, 1.270)):
        assert abs(m.osmotic_coefficient(q) - phi) < 0.0015


def test_dilute_limit_and_hand_value():
    assert math.isclose(m.osmotic_pressure(1e-6) / m.van_t_hoff(2e-6 / m.M_NACL), 1, abs_tol=1e-3)
    assert math.isclose(m.van_t_hoff(2 * 2 / 58.44), 8.314462618 * 298.15 * 4 / 58.44 / 1000)
    assert abs(1 / liquid(101.325, 25).v / 1000 - m.RHO_W) < 1e-5


def test_column_of_solution_gives_the_same_osmotic_pressure():
    """Second route: vapour above a high column, no chemical potential. Shares Raoult's law."""
    x, T, g = 1 - 1e-3, 298.15, 9.80665
    h = -m.R * T * math.log(x) / (0.018015 * g)          # vapour thins out by the factor x
    column = 997.05 * g * h                              # Pa
    potential = -m.R * T * math.log(x) / (0.018015 / 997.05)
    assert math.isclose(column, potential, rel_tol=1e-9)


def test_filmtec_constant_and_sea_water_table():
    """Ideal ions of sea water times 0.93 against the table: two sources that share nothing here."""
    phi = 1.12 * r.PSI * 1000 / (m.R * m.RHO_W)
    assert 0.92 < phi < 0.94
    assert abs(m.osmotic_coefficient(0.6206) - 0.923) < 0.001


def test_well_water_is_neutral():
    assert sum(n * z for n, z, _ in r.WELL.values()) == 0


def test_exact_solution_diffusion_against_the_straight_line():
    """Fick with the exponential, and its straight line: the error is half the exponent."""
    for dp in (1.5e6, 6e6):
        e = r.VW * dp / (m.R * 298.15)
        exact = 1 - math.exp(-e)
        assert abs(exact / e - (1 - e / 2)) < 0.001


def march(a, b, dp, c, qf, area, n=4000):
    """Second route to one element: local fluxes followed along the membrane, no mean."""
    q, s, qp, sp = qf, qf * c, 0.0, 0.0
    for _ in range(n):
        x = s / q
        cp = 0.0
        for _ in range(20):
            jw = a * (dp - m.osmotic_pressure(x) + m.osmotic_pressure(cp) if cp else dp - m.osmotic_pressure(x))
            cp = m.permeate(b, jw, x)
        d = area / n
        q, s, qp, sp = q - jw * d, s - jw * cp * d, qp + jw * d, sp + jw * cp * d
    return qp, sp / qp, s / q


def test_data_sheet_is_given_back_by_marching():
    q, cp, cc = march(m.SHEET["a"], m.SHEET["b"], 1.55, 2.0, 40000 / 24 / 0.15, 37, 400)
    assert abs(q * 24 / 1000 - 40) < 0.1
    assert abs(1 - cp / 2 - 0.995) < 1e-4
    assert abs(cc - 2 * m.concentration_factor(0.15, 0.995)) < 0.005


def test_least_pressure_is_the_inverse_of_the_cell():
    for t in (10, 25, 35):
        p = m.least_pressure(t=t)
        assert math.isclose(m.cell(p, t)[1], 15, rel_tol=1e-9)


def test_salt_flux_does_not_follow_pressure():
    a, b = m.cell(1.5), m.cell(0.75)
    assert abs(a[0] * a[1] / (b[0] * b[1]) - 1) < 0.01
    assert b[1] / a[1] > 2                               # more than doubled, because of osmosis


def test_lines_of_the_article():
    """Points read from Fig. 1c give back the slopes and intercepts printed by Li and Li."""
    s, i = r.line(r.points("new"))
    assert abs(s - 0.057) < 0.001 and abs(i - 26) < 1
    s, i = r.line(r.points("damaged"))
    assert abs(s - 0.126) < 0.001 and abs(i - 226) < 1
    assert len(r.points("new")) == 35 and len(r.points("damaged")) == 12


def test_salt_build_up_lowers_the_ratio_but_keeps_its_direction():
    q = [m.halving_with_polarisation(k) for k in (60, 150, 428, 1e9)]
    assert q == sorted(q) and q[0] > 1.4
    assert abs(q[-1] - 2.26) < 0.005


def test_leak_line_against_the_full_equations():
    """Water by diffusion plus a leak that follows dP, solved without the approximations of the straight line."""
    a, b, d, pi, c = 11.0, 0.044, 0.001, 2.5, 35000.0
    pts = []
    for dp in (4.0, 5.0, 6.0):
        jw = a * (dp - pi) + d * a * dp
        pts.append((c / jw, (b * c + d * a * dp * c) / (jw + b)))
    s, i = r.line(pts)
    assert abs(s / m.leak_line(b, d, a, pi) - 1) < 0.02 and abs(i / (d * c) - 1) < 0.05


def test_project_pressure_gives_back_the_first_design_and_hardly_moves():
    first = r.project_pressure(0.95)
    assert abs(first - r.bookdata.read("design", "first_pass_feed_pressure_winter")) < 1e-3
    assert 0.0015 < first - r.project_pressure(0.93) < 0.0025
