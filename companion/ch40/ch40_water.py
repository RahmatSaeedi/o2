"""Chapter 40: flushing, leak tests, start-up order, RO baseline, tank and loop tests.

    python companion/ch40/ch40_water.py
"""
from __future__ import annotations

import csv
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "design")]
import steam  # noqa: E402
from bookdata import constant, write_output  # noqa: E402
from ch40_steam import DATA, K_BRANCH, K_MAIN, d, fit, warm_up  # noqa: E402
from design_membrane import operate, temperature_factor  # noqa: E402


def shear(drop_kpa, diameter, length):
    """Wall shear stress (Pa) from the pressure drop of a full pipe: dp d / (4 L)."""
    return drop_kpa * 1000 * diameter / (4 * length)


def fills_needed(c0, target, left):
    """Fill-and-drain rounds until c0 r^n <= target."""
    n = 0
    while c0 * left ** n > target:
        n += 1
    return n


def water_numbers(t=20.0, p=500.0):
    """Volume expansion (1/K) and compressibility (1/MPa) of water from IAPWS-IF97."""
    v = steam.liquid(p, t).v
    beta = (steam.liquid(p, t + 1).v - steam.liquid(p, t - 1).v) / 2 / v
    kappa = -(steam.liquid(p + 200, t).v - steam.liquid(p - 200, t).v) / 0.4 / v
    return beta, kappa


def pipe_stretch(radius, wall, modulus, nu=0.3):
    """Relative volume growth of a closed thin pipe, 1/MPa: r (2.5 - 2 nu) / (t E)."""
    return radius / (wall * modulus) * (2.5 - 2 * nu)


def separate(a, b, c):
    """Leak rise per interval, water rise still to come at the start, ratio per interval."""
    x = 0.0 if abs(a - b) < 1e-9 else (b - c) / (a - b)
    water = 0.0 if x == 0 else (a - b) / (1 - x) ** 2
    return a - water * (1 - x), water, x


def leak_range(rises, u, rng, n=20000):
    """95 % range of the 10 min leak (kPa) when each of the four gauge readings has a random error u."""
    p, out = [0.0, rises[0], rises[0] + rises[1], sum(rises)], []
    for _ in range(n):
        q = [x + rng.gauss(0, u) for x in p]
        a, b, c = (q[k + 1] - q[k] for k in range(3))
        if abs(a - 2 * b + c) > 1e-9:
            out.append(2 * (a - (a - b) ** 2 / (a - 2 * b + c)))
    out.sort()
    return out[int(.025 * len(out))], out[int(.975 * len(out))]


def slow_water(tau=200.0, first=0.70):
    """Three rises of 5 min made only by water that evaporates slowly."""
    x = math.exp(-5 / tau)
    return first, first * x, first * x * x


def leak(rate_kpa_min, t=60.0, cd=0.6):
    """Air entering the chamber: g/min, and the round hole (mm) with choked flow that does it."""
    r_air = constant("gas_constant") / (constant("molar_mass_dry_air") / 1000)
    flow = rate_kpa_min * 1000 * d("chamber_volume") / (r_air * (t + 273.15))              # kg/min
    k, t0 = 1.4, d("room_temperature") + 273.15
    flux = cd * d("atmospheric_pressure") * 1000 * math.sqrt(k / (r_air * t0)) \
        * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))                                       # kg/(m2 s)
    return flow * 1000, math.sqrt(4 * flow / 60 / flux / math.pi) * 1000


# [start: order]
TASKS = {                                    # name: (hours, what must be finished before)
    "pretreatment": (2.0, []),               # rinse filter, softener, carbon to the drain
    "ro_flush": (0.5, ["pretreatment"]),
    "ro_first_hour": (1.0, ["ro_flush"]),
    "tank_rinse": (None, ["ro_first_hour"]),  # disinfectant out of both tanks, flow of one train
    "tank": (None, ["tank_rinse"]),          # 3 m3 at the flow of one train
    "ro_24h": (24.0, ["ro_first_hour"]),
    "second_pass": (1.0, ["ro_24h", "tank"]),
    "generator": (None, ["tank"]),
    "main": (0.5, ["generator"]),
    "sterilizers": (None, ["main"]),
    "integrated": (4.0, ["sterilizers", "second_pass"]),
}


def real_tasks(tanks=2, hours=24.0):
    """TASKS with the calculated durations; one train makes the permeate."""
    *_, tg, tw = warm_up()
    q, v = d("first_pass_permeate_flow"), d("permeate_tank_volume") / 2
    known = {"tank_rinse": tanks * fills_needed(50, .1, .05) * .95 * v / q, "tank": 3.0 / q,
             "generator": tg / 60, "sterilizers": tw / 60, "ro_24h": hours}
    return {k: (known.get(k, t), need) for k, (t, need) in TASKS.items()}


def order(tasks):
    """Earliest start and finish (h) of each task, and its slack (h)."""
    finish, start = {}, {}
    while len(finish) < len(tasks):
        ready = [k for k, (_, need) in tasks.items() if k not in finish and all(n in finish for n in need)]
        if not ready:
            raise ValueError("the tasks wait for each other")
        for k in ready:
            start[k] = max((finish[n] for n in tasks[k][1]), default=0.0)
            finish[k] = start[k] + tasks[k][0]
    late = {}
    for k in sorted(tasks, key=finish.get, reverse=True):
        after = [late[m] - tasks[m][0] for m in tasks if k in tasks[m][1]]
        late[k] = min(after, default=max(finish.values()))
    return start, finish, {k: late[k] - finish[k] for k in tasks}
# [end: order]


def ro(t, water_factor=1.0, salt_factor=1.0):
    r = operate(d("first_pass_permeate_flow"), d("first_pass_recovery"), d("softened_tds"), t,
                d("first_pass_array"), d("elements_per_housing"), d("membrane_element_area"),
                d("membrane_water_permeability"), d("membrane_salt_permeability"),
                d("softened_osmotic_pressure") / d("softened_tds"), water_factor, salt_factor, 0.05)
    return r


def driving(r, t, beta=1.1):
    """Mean net driving pressure (MPa) of a train from readings outside the housings."""
    per = d("softened_osmotic_pressure") / d("softened_tds") * (t + 273.15) / 298.15
    total = 1 - d("first_pass_permeate_flow") / r["feed"]
    mean = r["feed_tds"] * math.log(1 / total) / (1 - total)
    return r["pressure"] - r["drop"] / 2 - 0.05 - per * (beta * mean - r["tds"])


def permeability(r, t):
    area = d("first_pass_elements") * d("membrane_element_area")
    return d("first_pass_permeate_flow") * 1000 / area / temperature_factor(t) / driving(r, t)


def upper_failure(n, risk=0.05):
    """Largest chance of failure per demand that still gives n passes in n with chance `risk`."""
    return 1 - risk ** (1 / n)


def line_end(p1, flow, one):
    return math.sqrt(p1 * p1 - K_MAIN * flow ** 2 - K_BRANCH * one ** 2)


def main():
    say = ["flushing"]
    dia, length = d("rinse_loop_inside_diameter") / 1000, d("rinse_loop_length")
    tau = shear(d("rinse_loop_friction"), dia, length)
    q, vol = d("rinse_loop_flow"), d("rinse_loop_volume")
    say += [f"wall shear at {q:.2f} m3/h: {tau:.2f} Pa; at the return flow: "
            f"{tau * (d('rinse_loop_return_flow') / q) ** 1.75:.2f} Pa",
            f"flow for twice the shear: {q * 2 ** (1 / 1.75):.2f} m3/h, factor {2 ** (1 / 1.75):.3f}",
            f"one loop volume passes in {vol / (q * 1000 / 60):.2f} min"]
    v = d("permeate_tank_volume") / 2
    say += [f"tank {v:.0f} m3, 50 -> 0.1 mg/L: mixed {math.log(500):.2f} volumes = {v * math.log(500):.1f} m3 = "
            f"{v * math.log(500) / d('first_pass_permeate_flow'):.1f} h",
            f"fill and drain, 5 % left: {fills_needed(50, .1, .05)} fills, water {3 * .95 * v:.2f} m3 "
            f"= {3 * .95 * v / d('first_pass_permeate_flow'):.1f} h, end {50 * .05 ** 3:.5f} mg/L", ""]
    beta, kappa = water_numbers()
    grow = 3 * constant("thermal_expansion_austenitic_steel")
    wall = 1.65
    soft = pipe_stretch(dia * 500 + wall / 2, wall, constant("youngs_modulus_austenitic_steel") * 1000)
    rate = (beta - grow) / (kappa + soft)
    say += ["trapped water at 20 C",
            f"beta {beta:.3e} 1/K, kappa {kappa:.3e} 1/MPa",
            f"steel 3 alpha {grow:.3e} 1/K, pipe {soft:.3e} 1/MPa",
            f"pressure change {rate:.3f} MPa/K; 0.10 MPa is {0.1 / rate:.2f} K or {0.1 * (kappa + soft) * vol * 1000:.1f} mL",
            f"with 1 % air at 0.60 MPa abs: extra {0.01 / 0.6:.4f} 1/MPa, {(beta - grow) / (kappa + soft + .01 / .6):.4f} MPa/K",
            "", "vacuum test: three rises of 5 min, kPa"]
    for name, r in (("A", (1.70, 0.90, 0.50)), ("B", (0.70, 0.70, 0.70))):
        l, w, x = separate(*r)
        say.append(f"machine {name}: last 10 min {r[1] + r[2]:.2f}; leak {l:.3f} per 5 min, water {w:.2f}, ratio {x:.2f}")
    for rate_ in (constant("leak_test_limit_10min") / 10, 0.14, 0.02):
        g, hole = leak(rate_)
        say.append(f"leak {rate_:.2f} kPa/min: {g:.2f} g/min of air, hole {hole:.2f} mm")
    rng = random.Random(4)
    for name, r in (("A", (1.70, 0.90, 0.50)), ("example 2", (1.10, 0.80, 0.62))):
        for u in (0.01, 0.005):
            low, high = leak_range(r, u, rng)
            say.append(f"{name}, error {u} kPa in each reading: 10 min leak between {low:.1f} and {high:.1f} kPa")
    say.append("slow water, 200 min: " + " ".join(f"{slow:.3f}" for slow in slow_water()))
    say.append(f"water vapour of 3.2 kPa: {3200 * d('chamber_volume') / (461.5 * 333.15) * 1000:.0f} g")
    say.append(f"Kabul, same hole: factor {d('atmospheric_pressure_kabul') / d('atmospheric_pressure'):.3f}")
    tasks = real_tasks()
    start, finish, slack = order(tasks)
    say += ["", "task             start  finish   slack (h)"]
    say += [f"{k:15s} {start[k]:6.2f} {finish[k]:7.2f} {slack[k]:7.2f}" for k in tasks]
    for tanks, hours in ((2, 24), (1, 24), (2, 8), (1, 8)):
        s_, f_, k_ = order(real_tasks(tanks, hours))
        say.append(f"tanks rinsed first {tanks}, first pass {hours} h: second pass {f_['second_pass']:.2f}, "
                   f"steam {f_['sterilizers']:.2f}, test from {s_['integrated']:.2f} h")
    say += ["", "RO train 1.2 m3/h: T, factors of A and B, pressure MPa, mg/L, A found"]
    base = ro(18.0)
    curve = []
    for t, a, b in ((26, 1, 1), (18, 1, 1), (10, 1, 1), (10, .8, 1.5), (18, .8, 1.5), (11, 1, 1), (11, .85, 1)):
        r = ro(t, a, b)
        say.append(f"{t:3d} {a:5.2f} {b:4.1f} {r['pressure']:7.3f} {r['tds']:6.1f}  drop {r['drop']:.4f} "
                   f" NDP {driving(r, t):.3f}  A {permeability(r, t):.2f} ratio {permeability(r, t) / permeability(base, 18):.3f}")
    say += [f"TCF 18 C {temperature_factor(18):.4f}, 11 C {temperature_factor(11):.4f}",
            f"feed {base['feed']:.3f} m3/h, feed salinity {base['feed_tds']:.0f} mg/L; "
            f"osmotic per mg/L {d('softened_osmotic_pressure') / d('softened_tds'):.4e} MPa"]
    for i in range(33):
        t = 10 + i / 2
        curve.append((t, ro(t)["pressure"], ro(t, .8, 1.5)["pressure"]))
    f, pe, c = 1.72, 1.20, 0.47
    u = math.sqrt(f * f + pe * pe + c * c) * 0.02
    say += ["", f"flow balance {f} - {pe} - {c} = {f - pe - c:.3f}; u {u:.4f}, 2u {2 * u:.4f}",
            f"recovery p/f {pe / f:.3f}, p/(p+c) {pe / (pe + c):.3f}, 1-c/f {1 - c / f:.3f}"]
    area = math.pi / 4 * dia ** 2 * 3600
    say += ["", "return velocity of the rinse loop, draw 2 and 3 m3/h: "
            f"{(q - 2) / area:.2f} {(q - 3) / area:.2f} m/s",
            f"tank test: level 10 mm, 5 m2, {d('tank_reserve_volume') / 4:.2f} m3/h, 5 %: "
            f"{math.sqrt(2) * .01 * 5 / (.05 * d('tank_reserve_volume') / 4):.2f} h"]
    say.append("train on/off with 1 m3 band: demand, period h, run h")
    for dem in (0.07, 0.3, 0.6, 1.0):
        say.append(f"{dem:5.2f} {1 / dem + 1 / (1.2 - dem):6.2f} {1 / (1.2 - dem):6.2f}")
    back = 35 * math.pi / 4 * d("filter_diameter") ** 2
    say += [f"backwash flow {back:.1f} m3/h = {back * 1000 / 60:.0f} L/min; vacuum pumps "
            f"{4 * d('vacuum_pump_fresh_water'):.0f} L/min", ""]
    w = d("steam_branch_flow")
    say += [f"last sterilizer at 800 kPa, 148 kg/h: {line_end(800, 147.99, w):.0f} kPa",
            f"last sterilizer at 694 kPa, 207 kg/h: {line_end(693.8, 206.7, w):.0f} kPa",
            f"last sterilizer at 650 kPa, 207 kg/h: {line_end(650, 206.7, w):.0f} kPa", ""]
    say.append("n, largest failure chance with 95 % confidence")
    say += [f"{n:4d} {upper_failure(n):.3f}" for n in (1, 3, 10, 30, 59)]
    say.append(f"three tries, chance 0.3 each: {1 - .7 ** 3:.3f}; 0.5 each: {1 - .5 ** 3:.3f}")
    write_output(__file__, "b_water", fit(say))
    for name, head, rows in (("ro", "t,new,aged", curve),
                             ("vacuum", "t,a,b", [(x / 4, 3.2 * (1 - .5 ** (x / 20)) + .02 * x / 4, .14 * x / 4) for x in range(61)]),
                             ("repeat", "n,p", [(n, upper_failure(n)) for n in range(1, 61)])):
        with open(os.path.join(DATA, f"ch40-{name}.csv"), "w", newline="") as fh:
            out = csv.writer(fh)
            out.writerow(head.split(","))
            out.writerows([f"{x:.4f}" for x in r] for r in rows)


if __name__ == "__main__":
    main()
