"""Every printed number and every plotted line of chapter 13. Run: python companion/ch13/ch13_results.py"""
from __future__ import annotations

import csv
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import bookdata  # noqa: E402
sys.path.insert(1, os.path.join(os.path.dirname(HERE), "design"))
from design_membrane import operate, root  # noqa: E402
from ch06.ch06_flow import water  # noqa: E402
from ch13 import ch13_transport as m  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
VW = 18.01528 / m.RHO_W * 1e-6             # m3/mol
WELL = {"Na": (7, 1, 22.990), "Ca": (2, 2, 40.078), "Mg": (1.5, 2, 24.305),
        "HCO3": (5, -1, 61.017), "Cl": (5, -1, 35.453), "SO4": (2, -2, 96.06)}   # mmol/L, charge, g/mol
PSI, GFD = 6.894757e-3, 3.785411784 / 0.09290304 / 24    # MPa; L/(m2 h) per gal/(ft2 d)


def write_output(program, name, lines):
    bookdata.write_output(program, name, [w for s in lines for w in textwrap.wrap(
        s, 78, subsequent_indent="      ", drop_whitespace=True)])


def line(points):
    n = len(points)
    mx, my = sum(p[0] for p in points) / n, sum(p[1] for p in points) / n
    s = sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _ in points)
    return s, my - s * mx


def points(state):
    with open(os.path.join(HERE, "ch13_points.csv"), encoding="utf-8") as fh:
        return [(float(r["x"]), float(r["cp"])) for r in csv.DictReader(fh) if r["state"] == state]


def table(name, head, rows):
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(",".join(head) + "\n")
        fh.writelines(",".join(f"{v:.6g}" for v in r) + "\n" for r in rows)


def osmotic():
    c = 2.0
    ideal = m.van_t_hoff(2 * c / m.M_NACL)
    out = [f"RT at 25 C                       {m.R * 298.15:.1f} J/mol",
           f"2 g/L NaCl: ions {2 * c / m.M_NACL * 1000:.2f} mmol/L, ideal {ideal * 1000:.1f} kPa,"
           f" column {ideal * 1e6 / (997.05 * 9.80665):.1f} m",
           f"  molality {m.molality(c):.4f}, phi {m.osmotic_coefficient(m.molality(c)):.3f},"
           f" real {m.osmotic_pressure(c) * 1000:.1f} kPa"]
    for g in (0.5, 1, 2, 5, 10, 20, 35):
        q = m.molality(g)
        out.append(f"  c {g:4} g/L m {q:.4f} phi {m.osmotic_coefficient(q):.3f} ideal"
                   f" {m.van_t_hoff(2 * g / m.M_NACL):.4f} real {m.osmotic_pressure(g):.4f} MPa")
    total = sum(v[0] for v in WELL.values())
    mass = sum(v[0] * v[2] for v in WELL.values())
    plus = sum(v[0] * v[1] for v in WELL.values() if v[1] > 0)
    phi = 1.12 * PSI * 1000 / (m.R * m.RHO_W)
    out += [f"well water: {total} mmol/L, {mass:.0f} mg/L, + {plus} meq/L,"
            f" - {-sum(v[0] * v[1] for v in WELL.values() if v[1] < 0)} meq/L",
            f"  FilmTec constant 1.12 psi = {1.12 * PSI * 1000:.3f} kPa, phi {phi:.3f}",
            f"  osmotic pressure {phi * m.van_t_hoff(total / 1000) * 1000:.1f} kPa;"
            f" same mass of NaCl {m.osmotic_pressure(mass / 1000) * 1000:.1f} kPa"]
    s25 = {30: (2.166 + 2.238) / 2, 40: (2.931 + 3.030) / 2}
    sea = (s25[30] + s25[40]) / 2
    q = 35 / 0.965 / m.M_NACL
    nacl = m.osmotic_coefficient(q) * m.van_t_hoff(2 * q * m.RHO_W)
    out += [f"sea water 35 g/kg, 25 C (table, interpolated) {sea:.3f} MPa = {sea / 3.6:.2f} kWh/m3",
            f"  NaCl, same 35 g/kg: m {q:.4f}, phi {m.osmotic_coefficient(q):.3f}, {nacl:.3f} MPa"]
    grid = [i * 0.5 for i in range(81)]
    table("ch13-osmotic.csv", ["c", "real", "ideal"],
          [(g, m.osmotic_coefficient(q := g / (1000 - g) * 1000 / m.M_NACL) * m.van_t_hoff(2 * q * m.RHO_W),
            m.van_t_hoff(2 * g / (1000 - g) * 1000 / m.M_NACL * m.RHO_W)) for g in grid])
    write_output(__file__, "a_osmotic", out)
    return sea


def membrane():
    s = m.SHEET
    a_si = s["a"] / 3.6e6 / 1e6                          # m/(s Pa)
    prod = a_si * m.R * 298.15 * 2e-7 / VW
    out = [f"data sheet: J_w {s['jw']:.2f}, CF {m.concentration_factor(.15, .995):.4f}, c mean {s['cm']:.4f} g/L,"
           f" pi mean {m.osmotic_pressure(s['cm']):.4f}",
           f"  pi permeate {m.osmotic_pressure(s['cp']) * 1000:.2f} kPa",
           f"  A_w {s['a']:.2f} L/(m2 h MPa), B_s {s['b']:.4f} L/(m2 h)",
           f"  FilmTec's own A 0.125 gfd/psi = {0.125 * GFD / PSI:.1f}; with exp(0.7 Y) = {math.exp(.105):.3f}:"
           f" A {s['jw'] / (1.55 - 1.1107 * m.osmotic_pressure(s['cm'])):.1f}",
           f"  A_w {a_si:.3e} m/(s Pa); D times water fraction (0.2 um) {prod:.2e} m2/s",
           f"exponent V dP/RT at 1.5 MPa {VW * 1.5e6 / (m.R * 298.15):.4f}; at 6 MPa {VW * 6e6 / (m.R * 298.15):.4f}"]
    worst = m.from_data_sheet(34, 37, 1.55, 2.0, .15, .990)
    out.append(f"worst element of the sheet: A {worst['a']:.2f}, B {worst['b']:.3f}, pressure for 15 mg/L"
               f" {m.least_pressure(a=worst['a'], b=worst['b']):.2f} MPa,"
               f" cell at 1.5 MPa {m.cell(1.5, a=worst['a'], b=worst['b'])[1]:.1f} mg/L")
    # second test of the manual: 150 psi, 2 g/L, 10 % recovery
    cm = 2 * (1 + m.concentration_factor(.10, .994)) / 2
    jw = m.water_flux(s["a"], 150 * PSI, cm)
    cp = m.permeate(s["b"], jw, cm)
    out.append(f"second test 150 psi = {150 * PSI:.3f} MPa: c mean {cm:.3f}, pi {m.osmotic_pressure(cm):.3f}, J_w {jw:.1f} (30),"
               f" R {100 * (1 - cp / 2):.2f} % (99.4)")
    x = m.from_data_sheet(30 * 24 * 37 / 1000, 37, 70 * PSI, 2.0, .10, .986)
    out.append(f"XLE: dP {70 * PSI:.4f}, c mean {x['cm']:.4f}, pi {m.osmotic_pressure(x['cm']):.4f}, pi_p {m.osmotic_pressure(x['cp']):.4f},"
               f" A {x['a']:.1f}, B {x['b']:.3f}, B/A {x['b'] / x['a'] * 1000:.2f} kPa"
               f" (BW30 {s['b'] / s['a'] * 1000:.2f})")
    out.append(f"  15 mg/L at {m.least_pressure(a=x['a'], b=x['b']):.3f} MPa, J_w {x['b'] * (2 / .015 - 1):.1f};"
               f" BW30 J_w {s['b'] * (2 / .015 - 1):.2f}")
    write_output(__file__, "b_membrane", out)


def test_cell():
    out = [f"pi of the feed 25 C {m.osmotic_pressure(2) * 1000:.1f} kPa"]
    for t in (10, 25, 35):
        out.append(f"t {t}: fA {m.factor_a(t):.3f} fB {m.factor_b(t):.3f} A {m.SHEET['a'] * m.factor_a(t):.2f}"
                   f" B {m.SHEET['b'] * m.factor_b(t):.4f} pi {m.osmotic_pressure(2, t) * 1000:.1f} kPa"
                   f" P(15 mg/L) {m.least_pressure(t=t):.3f}")
        for p in (1.5, 0.75):
            jw, cp, q = m.cell(p, t)
            out.append(f"   {p:4} MPa: J_w {jw:.2f}  J_s {jw * cp / 1000:.4f} g/(m2 h)  c_p {cp:.2f} mg/L"
                       f"  R {100 * (1 - cp / 2000):.2f} %  {q:.3f} L/h")
    j1, c1, _ = m.cell(1.5)
    j2, c2, _ = m.cell(0.75)
    out += [f"halved pressure: J_w ratio {j2 / j1:.3f}, c_p ratio {c2 / c1:.3f}",
            f"  J_w {j1:.2f} -> {j2:.2f}; without osmosis c_p ratio {(j1 + m.SHEET['b']) / (j1 / 2 + m.SHEET['b']):.3f}"]
    # the same flow in the cold: pressure for the flux of 1.5 MPa and 25 C
    p10 = m.osmotic_pressure(2, 10) + j1 / (m.SHEET["a"] * m.factor_a(10))
    out.append(f"10 C, J_w {j1:.2f}: pressure {p10:.2f} MPa, c_p {m.cell(p10, 10)[1]:.2f} mg/L")
    mu = [water(t)[1] * 1000 for t in (10, 25, 35)]
    out.append(f"viscosity 10, 25, 35 C: {mu[0]:.4f} {mu[1]:.4f} {mu[2]:.4f} mPa s; ratios {mu[1] / mu[0]:.3f} {mu[1] / mu[2]:.3f}")
    ka, kb = m.slope(2.62), m.slope(4.06)
    out += [f"An et al.: water slope {ka:.0f} K = {ka * m.R / 1000:.1f} kJ/mol, salt {kb:.0f} K = {kb * m.R / 1000:.1f} kJ/mol",
            f"FilmTec 5 to 30 C: {m.factor_a(30) / m.factor_a(5):.2f} against 2.62;"
            f" energies {2640 * m.R / 1000:.1f}, {3020 * m.R / 1000:.1f} kJ/mol"]
    write_output(__file__, "c_cell", out)
    grid = [0.2 + 0.02 * i for i in range(91)]
    j0, s0 = j1, j1 * c1
    table("ch13-pressure.csv", ["p", "jw", "js", "cp"],
          [(p, 100 * m.cell(p)[0] / j0, 100 * m.cell(p)[0] * m.cell(p)[1] / s0, 100 * m.cell(p)[1] / c1)
           for p in grid if m.cell(p)[1] / c1 < 4.2])
    for t in (10, 25, 35):
        rows = [(p, m.cell(p, t)[1]) for p in grid if m.cell(p, t)[0] > 0]
        table(f"ch13-answer-{t}.csv", ["p", "cp"], [r for r in rows if r[1] <= 40])
    table("ch13-temperature.csv", ["t", "a", "b", "mu"],
          [(t, m.factor_a(t), m.factor_b(t), water(25)[1] / water(t)[1]) for t in range(5, 41)])


def leak():
    out = []
    for state, name in (("new", "new"), ("damaged", "damaged")):
        pts = points(state)
        s, i = line(pts)
        out.append(f"{name:8} {len(pts)} points: slope {s:.4f} L/(m2 h), intercept {i:.1f} mg/L,"
                   f" delta {i / 35000 * 100:.3f} %")
        table(f"ch13-leak-{state}.csv", ["x", "cp"], pts)
        for x in (1200, 2400, 4000):
            out.append(f"    x {x}: line {s * x + i:.0f}, through zero {s * x:.0f}")
    (s1, i1), (s2, i2) = line(points("new")), line(points("damaged"))
    out.append(f"ratios: slope {s2 / s1:.2f}, intercept {i2 / i1:.1f}")
    write_output(__file__, "d_leak", out)


def balance(sea):
    r = 0.995
    out = [f"CF(Y=0.15) {m.concentration_factor(.15, r):.3f}; CF(.5) {m.concentration_factor(.5, r):.3f};"
           f" CF(.75) {m.concentration_factor(.75, r):.3f}",
           f"sea water at 5.5 MPa: Y max {1 - sea / 5.5:.3f}; 2 g/L at 1.5 MPa: {1 - m.osmotic_pressure(2) / 1.5:.3f}",
           f"least work, sea: Y 0 {sea:.3f}, Y 0.5 {-sea * math.log(.5) / .5:.3f} MJ/m3 = {-sea * math.log(.5) / .5 / 3.6:.2f} kWh/m3",
           f"mean at Y 0.15: plain {(1 + 1 / .85) / 2:.4f}, logarithmic {-math.log(.85) / .15:.4f};"
           f" at 0.5: {(1 + 1 / .5) / 2:.3f}, {-math.log(.5) / .5:.3f}"]
    write_output(__file__, "e_balance", out)


def exercises():
    s = m.SHEET
    a, b = s["a"], s["b"]
    out = [f"1 dextrose 50 g/L (180.16): {m.van_t_hoff(50 / 180.16):.3f} MPa",
           f"2 CaCl2 1.11 g/L (110.98): {m.van_t_hoff(3 * 1.11 / 110.98) * 1000:.1f} kPa ideal; NaCl same mass"
           f" {m.van_t_hoff(2 * 1.11 / m.M_NACL) * 1000:.1f}",
           f"3 pressure for 25 L/(m2 h): {m.osmotic_pressure(2) + 25 / a:.3f} MPa, c_p {1000 * m.permeate(b, 25, 2):.1f}"]
    j = m.water_flux(a, 1.5, 4.0)
    out.append(f"4 feed 4 g/L, 1.5 MPa: pi {m.osmotic_pressure(4) * 1000:.0f}, J_w {j:.1f}, c_p {1000 * m.permeate(b, j, 4):.1f}")
    out.append(f"5 Y 0.75 R 0.99, c_f 0.5: CF {m.concentration_factor(.75, .99):.3f}")
    p = [(40, 60.0), (20, 100.0)]                        # J_w, c_p mg/L with c_f 2000
    s_, i_ = line([(2000 / q, c) for q, c in p])
    out.append(f"6 two points: slope {s_:.3f}, intercept {i_:.1f}, delta {i_ / 20:.2f} %")
    out.append(f"7 minimal pressure 20 mg/L 25 C: {m.least_pressure(.020):.3f} MPa, J_w {b * 99:.1f}")
    t = 15
    aw, bs = a * m.factor_a(t), b * m.factor_b(t)
    j = aw * (1.2 - m.osmotic_pressure(2, t))
    out.append(f"8 15 C 1.2 MPa: fA {m.factor_a(t):.3f} fB {m.factor_b(t):.3f} A {aw:.2f} B {bs:.4f} pi {m.osmotic_pressure(2, t):.4f}"
               f" J_w {j:.1f} c_p {1000 * m.permeate(bs, j, 2):.2f} flow {j * .014 * 1000 / 60:.2f} mL/min")
    total = sum(v[0] for v in WELL.values())
    pw = 1.12 * PSI * 298.15 * total / 1000
    out.append(f"ex1 well water pi {pw * 1000:.1f} kPa; 25 L/(m2 h): {pw + 25 / a:.3f} MPa;"
               f" concentrate at Y 0.75, R 0.98: CF {m.concentration_factor(.75, .98):.2f}, pi_c {pw * m.concentration_factor(.75, .98):.3f}")
    x = m.from_data_sheet(30 * 24 * 37 / 1000, 37, 70 * PSI, 2.0, .10, .986)
    q = 2 / .015 - 1
    out += [f"answer: B/A {b / a:.5f} MPa, second term {b / a * q:.3f}, at 35 C factor"
            f" {m.factor_b(35) / m.factor_a(35):.3f}, first term {m.osmotic_pressure(2, 35):.3f}",
            f"ex1: mean pi {pw * (1 + m.concentration_factor(.75, .98)) / 2:.3f}, pressure"
            f" {pw * (1 + m.concentration_factor(.75, .98)) / 2 + 25 / a:.3f}",
            f"ex2: B/A {x['b'] / x['a']:.5f}, at J_w 27.5 the low-pressure element gives {2000 * x['b'] / (27.5 + x['b']):.0f} mg/L",
            f"8 B of element 1 {55 * .003 / .997:.3f}, of element 2 {20 * .005 / .995:.3f};"
            f" R at 25: {100 * 25 / (25 + 55 * .003 / .997):.2f}, {100 * 25 / (25 + 20 * .005 / .995):.2f}"]
    for t in (10, 35):
        bt = b * m.factor_b(t)
        out.append(f"9 {t} C at J_w 25: B {bt:.4f}, c_p {1000 * m.permeate(bt, 25, 2):.1f}")
    write_output(__file__, "f_exercises", out)


def limits(sea):
    """Second round: what the main results depend on."""
    s = m.SHEET
    a, b, pi = s["a"], s["b"], m.osmotic_pressure(2)
    out = ["c_p ratio on halving, salt build-up exp(J_w/k): "
           + ", ".join(f"k {k}: {m.halving_with_polarisation(k):.2f}" for k in (60, 100, 150, 300, 428))]
    for t in (10, 35):
        f, pt = m.factor_a(t), m.osmotic_pressure(2, t)
        out.append(f"one temperature factor for water and salt, {t} C: 1.5 MPa {1000 * m.permeate(b * f, a * f * (1.5 - pt), 2):.1f} mg/L,"
                   f" at J_w 25 {1000 * m.permeate(b * f, 25, 2):.1f} mg/L, pressure for 15 mg/L {pt + b / a * (2 / .015 - 1):.2f} MPa")
    w = m.from_data_sheet(34, 37, 1.55, 2.0, .15, .990)
    for t in (25, 35):
        out.append(f"guaranteed values, {t} C: pressure for 15 mg/L {m.least_pressure(t=t, a=w['a'], b=w['b']):.2f} MPa,"
                   f" B/A {w['b'] / w['a'] * (2 / .015 - 1):.2f}, at 1.5 MPa {m.cell(1.5, t, w['a'], w['b'])[1]:.1f} mg/L")
    j = (-b + math.sqrt(b * b + 4 * a * pi * b)) / 2
    out.append(f"flux at dP = pi of the feed, J(J+B) = A pi B: {j:.2f} L/(m2 h), {100 * j / m.cell(1.5)[0]:.1f} % of 1.5 MPa")
    for dp, q in ((1.5e6, pi * 1e6), (6e6, sea * 1e6)):
        x, y = VW * (dp - q) / (m.R * 298.15), VW * q / (m.R * 298.15)
        out.append(f"straight line against the exponential form at {dp / 1e6} MPa, pi {q / 1e6:.2f}:"
                   f" {100 * (1 - math.exp(-y) * (1 - math.exp(-x)) / x):.1f} %")
    out.append(f"second test: pressure for 30 L/(m2 h) {.170 + 30 / a:.2f} MPa against {150 * PSI:.2f}")
    for name, d, aw in (("new", .0005, 10.6), ("damaged", .004, 11.5)):
        out.append(f"leak slope, {name}: B_s 0.044, delta {100 * d} %, A_w {aw}, pi 2.5: {m.leak_line(.044, d, aw, 2.5):.3f}")
    low, high = ((-math.log(1 - y) / y) * math.exp(.7 * y) for y in (.03, .23))
    out.append(f"c beside the membrane over feed, recovery 3 to 23 %: {low:.2f} to {high:.2f}")
    for state in ("new", "damaged"):
        q = [(x * math.exp(35000 / x / 100), cp) for x, cp in points(state)]
        out.append(f"{state}: further build-up exp(J_w/100): slope {line(q)[0]:.3f}, intercept {line(q)[1]:.0f}")
    q = [1000 * (m.permeate(b, m.cell(p)[0], 2) + .006 * 2) for p in (1.5, .75)]
    out.append(f"cell with a leak of 0.6 %: {q[0]:.0f} and {q[1]:.0f} mg/L, ratio {q[1] / q[0]:.1f}")
    co2 = 20 / 44.01
    h = math.sqrt(10 ** -6.352 * co2 / 1000) * 1000
    salt = 9.4 / m.M_NACL
    out.append(f"20 mg/L CO2 = {co2:.3f} mmol/L: H+ {h:.4f} mmol/L, {h * (349.6 + 44.3):.1f} uS/cm;"
               f" 9.4 mg/L NaCl = {salt:.3f} mmol/L, {salt * (49.95 + 76.35):.1f} uS/cm")
    mean = -math.log(.25) / .75
    pw = 1.12 * PSI * 298.15 * sum(v[0] for v in WELL.values()) / 1000
    out.append(f"example 1, Y 0.75: exact mean {mean:.2f}, pi {pw * mean:.3f}, pressure {pw * mean + 25 / a:.3f} MPa")
    out.append(f"exercise 10: sea {m.leak_line(.044, .001, 11, 2.5):.4f} ({m.leak_line(.044, .001, 11, 2.5) / .044:.2f}),"
               f" cell {m.leak_line(b, .001, a, pi):.4f} ({m.leak_line(b, .001, a, pi) / b:.3f})")
    out.append(f"exercise 11: Y max {1 - sea / 6:.3f}, least work at Y 0.4 {-sea * math.log(.6) / .4:.2f} MJ/m3"
               f" = {-sea * math.log(.6) / .4 / 3.6:.2f} kWh/m3; pump {6 / .4:.0f} MJ/m3 = {6 / .4 / 3.6:.2f} kWh/m3")
    write_output(__file__, "g_limits", out)


def project_pressure(phi):
    """Winter feed pressure (MPa) of the first design of the book, with another osmotic coefficient of its water."""
    d = lambda name: bookdata.read("design", name)  # noqa: E731
    pi = d("softened_osmotic_pressure") / d("softened_tds")          # MPa per mg/L, with the coefficient of the first design

    def run(tds, per_mg):
        return operate(d("first_pass_permeate_flow"), d("first_pass_recovery"), tds, d("raw_water_temperature_winter"),
                       d("first_pass_array"), d("elements_per_housing"), d("membrane_element_area"),
                       d("membrane_water_permeability"), d("membrane_salt_permeability"), per_mg,
                       d("membrane_water_ageing"), d("membrane_salt_ageing"), 0.05)
    # the salt of the fresh feed is not published; it is found from the published salt at the first element
    tds = root(lambda x: run(x, pi)["feed_tds"] - d("first_pass_feed_tds"), 300, 1500)
    return run(tds, pi * phi / d("osmotic_coefficient"))["pressure"]


def project():
    first, revised = project_pressure(0.95), project_pressure(0.93)
    write_output(__file__, "h_project", [
        f"winter feed pressure of the first design: {first * 1000:.1f} kPa with phi 0.95,"
        f" {revised * 1000:.1f} with 0.93, difference {(first - revised) * 1000:.1f} kPa"])


def hand_over():
    s, src = m.SHEET, "computed from the BW30-400 data sheet (bw30400_2020); polarisation not separated"
    rec = lambda v, u, n, s=src: {"value": round(v, 4), "unit": u, "note": n, "tag": "computed", "source": s,  # noqa: E731
                                  "retrieved": "2026-12-25"}
    bookdata.publish("ch13", {
        "brackish_membrane_water_permeability_25c": rec(s["a"], "L/(m2 h MPa)", "apparent A_w of a brackish-water element, NaCl, 25 C"),
        "brackish_membrane_salt_permeability_25c": rec(s["b"], "L/(m2 h)", "apparent B_s of the same element, NaCl, 25 C"),
        "salt_permeability_temperature_constant": rec(m.slope(4.06), "K", "k in B(T)/B(25 C) = exp[k(1/298.15 - 1/T)]; another membrane, 88 to 92 % rejection, 12 bar",
                                                     "computed from the ratio 4.06 between 5 and 30 C of An et al. 2023 (an2023)")})


if __name__ == "__main__":
    sea = osmotic()
    membrane()
    test_cell()
    leak()
    balance(sea)
    exercises()
    limits(sea)
    project()
    hand_over()
