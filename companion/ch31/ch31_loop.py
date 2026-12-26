"""Chapter 31: the dialysis loop, its membranes and its hot-water disinfection.

    python companion/ch31/ch31_loop.py        # writes expected/*.txt
"""
from __future__ import annotations

import csv
import functools
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402
from steam import liquid  # noqa: E402

G = constant("standard_gravity")
PI = math.pi
ZERO = 273.15
DENSITY = 998.0                 # kg/m3, as in the project numbers
CP = 4.186                      # kJ/(kg K), liquid water
TUBES = (16.0, 22.1, 34.8)      # inside diameter, mm


@functools.lru_cache(None)
def D(key):
    return read("design", key)


# ---------------------------------------------------------------- loop
def viscosity(t):
    """Water, Pa s (the formula of the project numbers, good to 1 percent)."""
    return 2.414e-5 * 10 ** (247.8 / (t + ZERO - 140))


def darcy(re, rough=0.0):
    """Darcy friction factor: laminar, or Swamee and Jain."""
    if re < 2300:
        return 64 / re
    return 0.25 / math.log10(rough / 3.7 + 5.74 / re ** 0.9) ** 2


# [start: loop]
def supply(draw, u_min, d_mm):
    """Return and supply flow (m3/h) and supply velocity (m/s) of a ring."""
    area = PI / 4 * (d_mm / 1000) ** 2
    back = 3600 * u_min * area
    return back, draw + back, (draw + back) / 3600 / area
# [end: loop]


def friction(flow, length, d_mm, t=15.0, rough=1.5e-6):
    """Pressure loss, kPa, of `length` m of tube at `flow` m3/h."""
    d = d_mm / 1000
    u = flow / 3600 / (PI / 4 * d * d)
    if u <= 0:
        return 0.0, 0.0, 0.0
    re = DENSITY * u * d / viscosity(t)
    return darcy(re, rough / d) * length / d * DENSITY * u * u / 2 / 1000, u, re


def profile(flow_in, each, n=24, first=40.0, last=120.0, total=160.0, d_mm=22.1, end=200.0):
    """Rows (x, flow, velocity, pressure) of a ring with n equal, equally spaced draws."""
    xs = [first + (last - first) * i / (n - 1) for i in range(n)]
    cuts = [0.0] + xs + [total]
    flows = [flow_in - each * i for i in range(n + 1)]
    drops = [friction(flows[i], cuts[i + 1] - cuts[i], d_mm)[0] for i in range(n + 1)]
    p, rows = end + sum(drops), []
    for i in range(n + 1):
        u = friction(flows[i], 1, d_mm)[1]
        rows.append((cuts[i], flows[i], u, p))
        p -= drops[i]
        rows.append((cuts[i + 1], flows[i], u, p))
    return rows


def travel(rows, x):
    """Seconds from the start of the ring to position x."""
    t = 0.0
    for a, b in zip(rows[::2], rows[1::2]):
        if a[0] >= x:
            break
        t += (min(b[0], x) - a[0]) / a[2]
    return t


# ---------------------------------------------------------------- membranes
@functools.lru_cache(None)
def tcf(t):
    k = constant("filmtec_tcf_above_25c" if t >= 25 else "filmtec_tcf_below_25c")
    return math.exp(k * (1 / 298.15 - 1 / (t + ZERO)))


# [start: element]
def element(q, c, p, t, back):
    """One 4040 element: feed q (m3/h), c (mg/L), p (MPa). Returns flux, permeate, drop."""
    a = D("membrane_water_permeability") * tcf(t) * D("membrane_water_ageing")
    b = D("membrane_salt_permeability") * tcf(t) * D("membrane_salt_ageing")
    area, pi = D("membrane_element_area"), D("softened_osmotic_pressure") / D("softened_tds")
    lo, hi = 1e-6, 0.6                              # recovery of the element
    for _ in range(60):
        y = (lo + hi) / 2
        flux = y * q * 1000 / area
        wall = math.exp(0.7 * y) * c * -math.log(1 - y) / y
        cp = b * wall / (flux + b)
        drop = 0.012 * (q * (1 - y / 2)) ** 1.7
        possible = a * (p - drop / 2 - back - pi * (wall - cp))
        lo, hi = (y, hi) if possible > flux else (lo, y)
    return flux, cp, drop
# [end: element]


def second_pass(q2, y2, tds, t, back, vessels=(2, 1), per=3, least=0.70):
    """Feed pressure for permeate q2 (m3/h) at recovery y2, with concentrate recycle."""
    fresh = q2 / y2
    waste = fresh - q2
    recycle = max(least * vessels[-1] - waste, 0.0)

    def march(p, c0):
        q, c, pp, made, salt, rows = fresh + recycle, c0, p, 0.0, 0.0, []
        for n in vessels:
            for _ in range(per):
                j, cp, drop = element(q / n, c, pp, t, back)
                w = n * j * D("membrane_element_area") / 1000
                rows.append((n, q / n, c, j, cp, pp))
                c = (q * c - w * cp) / (q - w)
                q, pp, made, salt = q - w, pp - drop, made + w, salt + w * cp
        return made, salt / made, c, p - pp, rows

    c0 = tds
    for _ in range(40):
        lo, hi = back, 3.0
        for _ in range(45):
            p = (lo + hi) / 2
            made, cp, cc, drop, rows = march(p, c0)
            lo, hi = (p, hi) if made < q2 else (lo, p)
        new = (fresh * tds + recycle * cc) / (fresh + recycle)
        if abs(new - c0) < 1e-7 * tds:
            break
        c0 = new
    return dict(pressure=p, tds=cp, concentrate_tds=cc, drop=drop, fresh=fresh, waste=waste,
                recycle=recycle, feed=fresh + recycle, feed_tds=c0, rows=rows)


# ---------------------------------------------------------------- heat
D_OUT, WALL_K = 25.4e-3, constant("stainless_304_conductivity")
AIR, HOT, START = 22.0, 85.0, 15.0
SKID = 50.0                     # L, water in the heater vessel and its pipes
HEATER = 9.0                    # kW
INSULATION = 0.020              # m


def loss_per_metre(insulation):
    """W/(m K) from the tube wall to the room; the resistance of water and steel is left out."""
    d2 = D_OUT + 2 * insulation
    r = 1 / (D("outside_film_coefficient") * PI * d2)
    if insulation:
        r += math.log(d2 / D_OUT) / (2 * PI * D("insulation_conductivity"))
    return 1 / r


def water(t):
    """Density (kg/m3) and heat capacity (kJ/(kg K)) of hot water at 400 kPa absolute, IAPWS-IF97."""
    w = liquid(400, t)
    return 1 / w.v, w.cp


def steel_area(d_mm=22.1):
    return PI / 4 * (D_OUT ** 2 - (d_mm / 1000) ** 2)


def hot_loop(insulation, flow=None, length=160.0, supply_t=HOT, power=HEATER, skid=SKID, volume=None):
    flow = flow or D("dialysis_loop_return_flow")
    volume = volume or D("dialysis_loop_volume")
    u = loss_per_metre(insulation)
    rho, cp = water(supply_t)
    m = flow * rho / 3600                                       # kg/s
    end = AIR + (supply_t - AIR) * math.exp(-u * length / (m * cp * 1000))
    rho50, cp50 = water((START + supply_t) / 2)
    capacity = (volume + skid) * rho50 / 1000 * cp50 \
        + D("steel_density") * steel_area() * length * D("steel_heat_capacity")          # kJ/K
    ul = u * length / 1000                                      # kW/K
    limit = AIR + power / ul
    time = capacity / ul * math.log((limit - START) / (limit - supply_t)) if limit > supply_t else math.inf
    return dict(u=u, ul=ul * 1000, end=end, capacity=capacity, limit=limit, time=time,
                loss=ul * (supply_t - AIR), m=m, mcp=m * cp * 1000)


def a0_rate(t):
    """Seconds at 80 C per second at t (z = 10 K)."""
    return 10 ** ((t - 80) / 10)


def fin(length, insulation, base):
    """End temperature of a full, closed side tube heated at one end by conduction only."""
    m = math.sqrt(loss_per_metre(insulation) / fin_conduct())
    return m, AIR + (base - AIR) / math.cosh(m * length)


def fin_conduct():
    """kA of the steel wall and the still water, W m/K."""
    return WALL_K * steel_area() + 0.65 * PI / 4 * 22.1e-3 ** 2


def fin_store():
    """Heat capacity of one metre of steel tube and still water, J/(m K)."""
    return D("steel_density") * steel_area() * D("steel_heat_capacity") * 1000 + 998 * PI / 4 * 22.1e-3 ** 2 * 4186


def fin_after(length, insulation, base, seconds, n=40):
    """End temperature after a start from room temperature, by steps in time and place."""
    dx, k = length / n, fin_conduct() / fin_store()
    dt, loss = 0.4 * dx * dx / k, loss_per_metre(insulation) / fin_store()
    x, steps = [1.0] + [0.0] * n, max(1, round(seconds / dt))
    dt = seconds / steps
    for _ in range(steps):
        x = [1.0] + [x[i] + dt * (k * (x[i - 1] - 2 * x[i] + x[min(i + 1, n) if i < n else n - 1]) / dx ** 2 - loss * x[i])
                     for i in range(1, n + 1)]
    return AIR + (base - AIR) * x[-1]


def wrap(lines):
    return [w for s in lines for w in textwrap.wrap(s.strip(), 76, subsequent_indent="      ", drop_whitespace=True,
                                                    initial_indent=" " * (len(s) - len(s.lstrip())))]


def table(path, head, rows):
    with open(os.path.join(ROOT, "diagrams", "data", path), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([[f"{v:.5g}" for v in r] for r in rows])


def main():
    draw, umin = D("dialysis_station_flow_total"), D("loop_minimum_velocity")
    out = ["tube mm  return  supply m3/h  velocity m/s  friction kPa  elements"]
    for u in (0.4572, umin, 0.9144):
        out.append(f"least velocity {u:.3f} m/s")
        for d in TUBES:
            back, sup, us = supply(draw, u, d)
            dp = friction(sup, 160, d)[0]
            out.append(f"{d:6.1f} {back:8.4f} {sup:8.4f} {us:10.3f} {dp:12.1f} {sup * 1000 / 25 / 7.2:9.2f}")
    back, sup, us = supply(draw, umin, 22.1)
    dp, _, re = friction(sup, 160, 22.1)
    out += [f"supply Re {re:.0f}  f {darcy(re, 1.5e-6 / .0221):.5f}  viscosity {viscosity(15):.6f}",
            f"return Re {friction(back, 1, 22.1)[2]:.0f}",
            f"pump head {(dp + 200) * 1000 / DENSITY / G:.3f} m",
            f"volume {PI / 4 * .0221 ** 2 * 160 * 1000:.2f} L, once round {PI / 4 * .0221 ** 2 * 160 / sup * 3600:.0f} s",
            f"last piece without return: {supply(0, 0, 22.1)[0]:.1f}; one station "
            f"{.03 / 3600 / (PI / 4 * .0221 ** 2):.4f} m/s, Re {friction(.03, 1, 22.1)[2]:.0f}"]
    q2 = D("second_pass_permeate_flow")
    full, idle = profile(q2, 0.03), profile(q2, 0.0)
    out += [f"all draw : start {full[0][3]:.1f} first {full[1][3]:.1f} last station {full[-2][3]:.1f} kPa, "
            f"end velocity {full[-1][2]:.3f}",
            f"no draw  : start {idle[0][3]:.1f} first {idle[1][3]:.1f} last station {idle[-2][3]:.1f} kPa",
            f"travel s : first {travel(full, 40):.1f} last {travel(full, 120):.1f} end {travel(full, 160):.1f}; "
            f"idle last {travel(idle, 120):.1f}"]
    left = back - 0.4
    out += [f"0.4 m3/h taken before the end: return {left:.3f} m3/h, {friction(left, 1, 22.1)[1]:.3f} m/s"]
    write_output(__file__, "c_loop", out)
    table("ch31-full.csv", ["x", "q", "u", "p"], full)
    table("ch31-idle.csv", ["x", "q", "u", "p"], idle)
    table("ch31-tube.csv", ["d", "sup", "back"],
          [(d, supply(draw, umin, d)[1], supply(draw, umin, d)[0]) for d in range(10, 41)])

    back_mpa = D("dialysis_loop_pump_head") * DENSITY * G / 1e6
    cold = second_pass(q2, D("second_pass_recovery"), D("first_pass_permeate_tds_winter"), 15, back_mpa)
    warm = second_pass(q2, D("second_pass_recovery"), D("first_pass_permeate_tds"), 26, back_mpa)
    out = [f"elements needed {q2 * 1000 / 25 / 7.2:.3f}  real flux {q2 * 1000 / 9 / 7.2:.2f}",
           f"fresh {cold['fresh']:.4f} waste {cold['waste']:.4f} recycle {cold['recycle']:.4f} feed {cold['feed']:.4f}",
           f"TCF 15 C {tcf(15):.4f}  26 C {tcf(26):.4f}",
           f"back {back_mpa:.4f} MPa", f"winter pressure {cold['pressure']:.4f} drop {cold['drop']:.4f} tds {cold['tds']:.4f}",
           f"summer pressure {warm['pressure']:.4f} tds {warm['tds']:.4f} concentrate {warm['concentrate_tds']:.2f} "
           f"feed {warm['feed_tds']:.2f}",
           f"power {cold['feed'] / 3.6 * cold['pressure'] / .5:.4f} kW",
           "summer: vessels, flow per vessel, salt in, flux, permeate salt, pressure"]
    out += ["  ".join(f"{v:8.3f}" for v in r) for r in warm["rows"]]
    a = D("membrane_water_permeability") * tcf(15) * .8
    j = q2 * 1000 / 9 / 7.2
    b26 = D("membrane_salt_permeability") * tcf(26) * 1.5
    y = q2 / warm["feed"]
    mean = warm["feed_tds"] * -math.log(1 - y) / y
    npd = second_pass(q2, .85, D("first_pass_permeate_tds"), 26, back_mpa, least=0.0)
    out += [f"hand: J/A {j / a:.4f} MPa, sum {j / a + back_mpa + cold['drop'] / 2:.4f}",
            f"hand: B {b26:.4f} y {y:.4f} mean {mean:.1f} beta {math.exp(.7 * .18):.3f} cp {b26 / j * mean * math.exp(.7 * .18):.3f}",
            f"without recycle tds {npd['tds']:.3f}",
            "passage of pass 2: " + ", ".join(f"{t} {second_pass(q2, y2, 28.014, 26, back_mpa, least=le)['tds'] / 28.014:.4f}"
                                              for t, y2, le in (("recovery 0.70 no recycle", .70, 0.0),
                                                                ("0.85 no recycle", .85, 0.0), ("0.85 with recycle", .85, .70))),
            f"loop pressure by a separate pump {q2 / 3.6 * back_mpa / .5:.4f} kW at 0.50, {q2 / 3.6 * back_mpa / .45:.4f} at 0.45",
            f"extra power of back pressure {cold['feed'] / 3.6 * back_mpa / .5:.4f} kW",
            f"day: hours {sum(D('second_pass_run_profile')):.2f} energy {sum(D('second_pass_run_profile')) * D('second_pass_pump_power'):.2f} kWh"
            f" per m3 used {sum(D('second_pass_run_profile')) * D('second_pass_pump_power') / D('dialysis_water_design_day'):.3f}",
            f"night always on: {7 * .75 * D('second_pass_pump_power'):.2f} kWh/d, concentrate {7 * .75 * cold['waste']:.3f} m3/d"]
    r = functools.partial(read, "revised_water")
    out += [f"revised, all night on: permeate {D('permeate_design_day'):.2f} -> {r('permeate_design_day'):.2f} m3/d, first pass "
            f"{r('permeate_design_day') / D('first_pass_permeate_flow'):.2f} h/d, to the drain "
            f"{(24 - r('first_pass_run_hours_design_day')) * cold['waste']:.2f} m3/d",
            f"revised concentrate {r('second_pass_concentrate_tds_winter'):.0f} winter, {r('second_pass_concentrate_tds_summer'):.0f} summer mg/L"]
    write_output(__file__, "d_membranes", wrap(out))

    out = []
    rows = []
    for name, ins in (("bare", 0.0), ("20 mm", INSULATION)):
        h = hot_loop(ins)
        r = a0_rate(h["end"])
        out += [f"{name}: U' {h['u']:.4f} W/(m K), total {h['ul']:.1f} W/K, loss {h['loss']:.2f} kW, end {h['end']:.2f} C",
                f"   capacity {h['capacity']:.1f} kJ/K, limit {h['limit']:.1f} C, time to 85 C {h['time'] / 3600:.2f} h",
                f"   A0 rate at end {r:.3f}, 600 needs {600 / r:.0f} s; 190 s gives {190 * r:.0f}; 10 min gives {600 * r:.0f}"]
        for x in range(0, 161, 10):
            rows.append((x, ins * 1000, AIR + (HOT - AIR) * math.exp(-h["u"] * x / h["mcp"])))
    out += [f"rate at 85 {a0_rate(85):.3f}, 600 needs {600 / a0_rate(85):.0f} s", f"steel kg/m {7980 * steel_area():.3f}",
            f"m {h['m']:.4f} kg/s, m cp {h['mcp']:.1f} W/K, water at 85 C {water(85)[0]:.1f} kg/m3 {water(85)[1]:.3f} kJ/(kg K); "
            f"at 50 C {water(50)[0]:.1f} {water(50)[1]:.3f}",
            f"growth of 40 m from 15 to 85 C: {constant('thermal_expansion_austenitic_steel') * 70 * 40000:.1f} mm"]
    for ins in (0.0, INSULATION):
        for L in (0.05, 0.10, 0.20):
            m, te = fin(L, ins, 82.0)
            out.append(f"side tube {L * 1000:.0f} mm, insulation {ins * 1000:.0f} mm: m {m:.2f} 1/m, end {te:.1f} C")
    out += [f"side tube: kA {fin_conduct():.4g} W m/K, stores {fin_store():.0f} J/(m K), L2/a of 100 mm "
            f"{.01 * fin_store() / fin_conduct() / 3600:.2f} h"]
    out += [f"  after {s / 60:.0f} min: bare {fin_after(.1, 0.0, 82, s):.1f}, insulated {fin_after(.1, INSULATION, 82, s):.1f} C"
            for s in (600, 3600, 14400)]
    diff = 1.4e-9
    out += [f"diffusion L2/D: {L * 1000:.0f} mm {L * L / diff:.3g} s = {L * L / diff / 86400:.3g} d" for L in (.005, .02, .1)]
    out += [f"rinse 2000 to 1 mg/L: {math.log(2000):.2f} volumes, {math.log(2000) * D('dialysis_loop_volume') / 1000 / back * 60:.1f} min,"
            f" {math.log(2000) * D('dialysis_loop_volume'):.0f} L"]
    write_output(__file__, "f_disinfection", wrap(out))
    table("ch31-hot0.csv", ["x", "t"], [(x, t) for x, i, t in rows if i == 0])
    table("ch31-hot20.csv", ["x", "t"], [(x, t) for x, i, t in rows if i])
    table("ch31-fin.csv", ["x", "bare", "ins"],
          [(x, *[AIR + 60 * math.cosh(fin(.1, i, 82)[0] * (.1 - x / 1000)) / math.cosh(fin(.1, i, 82)[0] * .1)
                 for i in (0.0, INSULATION)]) for x in range(0, 101, 5)])


if __name__ == "__main__":
    main()
