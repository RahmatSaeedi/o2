"""Appendix A: the small numerical methods of the book, on examples with known answers.

    python companion/appA/appA_math.py
"""
from __future__ import annotations

import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


# [start: trapezoid]
def trapezoid(x, y):
    """Area under the straight lines that join the points."""
    return sum((x[i + 1] - x[i]) * (y[i + 1] + y[i]) / 2 for i in range(len(x) - 1))
# [end: trapezoid]


def first_order(t, start, final, tau):
    return final + (start - final) * math.exp(-t / tau)


def euler(start, final, tau, step, n):
    """Explicit Euler for dy/dt = (final - y)/tau; the list of n+1 values."""
    y = [start]
    for _ in range(n):
        y.append(y[-1] + step * (final - y[-1]) / tau)
    return y


def linear(x, x0, x1, y0, y1):
    return y0 + (x - x0) * (y1 - y0) / (x1 - x0)


def loglinear(x, x0, x1, y0, y1):
    return math.exp(linear(x, x0, x1, math.log(y0), math.log(y1)))


def solve2(a11, a12, b1, a21, a22, b2):
    d = a11 * a22 - a12 * a21
    if d == 0:
        raise ValueError("the two equations are not independent")
    return (b1 * a22 - a12 * b2) / d, (a11 * b2 - b1 * a21) / d


# horizontal cylindrical tank: theta - sin(theta) = 2 pi * filled share
def segment(theta, share):
    return theta - math.sin(theta) - 2 * math.pi * share


# [start: newton]
def newton(share, theta, tol=1e-10):
    """Angle of the wetted arc; returns every estimate."""
    out = [theta]
    while abs(segment(out[-1], share)) > tol:
        out.append(out[-1] - segment(out[-1], share) / (1 - math.cos(out[-1])))
    return out
# [end: newton]


def bisect(share, low, high, tol):
    n = 0
    while high - low > tol:
        mid = (low + high) / 2
        n += 1
        if segment(low, share) * segment(mid, share) <= 0:
            high = mid
        else:
            low = mid
    return (low + high) / 2, n


def fixed_point(share, theta, n):
    out = [theta]
    for _ in range(n):
        out.append(2 * math.pi * share + math.sin(out[-1]))
    return out


def depth(theta):
    return (1 - math.cos(theta / 2)) / 2


def line_fit(x, y):
    """Least squares: intercept, slope, residual standard deviation, Sxx."""
    n, mx, my = len(x), sum(x) / len(x), sum(y) / len(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b1 = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    b0 = my - b1 * mx
    s = math.sqrt(sum((b - b0 - b1 * a) ** 2 for a, b in zip(x, y)) / (n - 2))
    return b0, b1, s, sxx


def spread(x):
    """Mean, standard deviation (n - 1) and standard deviation of the mean."""
    n, mean = len(x), sum(x) / len(x)
    s = math.sqrt(sum((v - mean) ** 2 for v in x) / (n - 1))
    return mean, s, s / math.sqrt(n)


def inside(k):
    """Normal distribution: probability within k standard deviations of the mean."""
    return math.erf(k / math.sqrt(2))


def poisson(j, mean):
    return mean ** j * math.exp(-mean) / math.factorial(j)


def at_least_one(mean):
    return -math.expm1(-mean)


def pump_uncertainty(rel_p, rel_v, power, n=200000):
    """Relative standard uncertainty of a product: formula and random draws."""
    rnd = random.Random(1)
    draws = [power * (1 + rnd.gauss(0, rel_p)) * (1 + rnd.gauss(0, rel_v)) for _ in range(n)]
    m = sum(draws) / n
    sd = math.sqrt(sum((d - m) ** 2 for d in draws) / (n - 1))
    return math.hypot(rel_p, rel_v), sd / power


def save(name, header, rows):
    os.makedirs(DATA, exist_ok=True)
    text = "\n".join([",".join(header)] + [",".join(f"{v:.6g}" for v in r) for r in rows]) + "\n"
    path = os.path.join(DATA, name)
    if os.path.exists(path) and open(path, encoding="utf-8").read() == text:
        return                               # unchanged data must not make its figure stale
    with open(path, "w", newline="\n", encoding="utf-8") as fh:
        fh.write(text)


CAL_X = [0, 100, 200, 300, 400]
CAL_Y = [4.05, 7.92, 12.08, 15.94, 20.06]


def heater(t):
    return 12 * math.exp(-t / 10)


def main() -> None:
    from appA_units import pump

    k = math.log(10) / 2
    t5 = [0, 5, 10, 15, 20]
    area, exact = trapezoid(t5, [heater(t) for t in t5]), 120 * (1 - math.exp(-2))
    t25 = [2.5 * i for i in range(9)]
    fine = trapezoid(t25, [heater(t) for t in t25])
    est = 25 / 12 * (1.2 - 1.2 * math.exp(-2))
    e1, e9 = euler(400, 50, 4, 1, 16), euler(400, 50, 4, 9, 3)
    nw = newton(.25, 2.0)
    fp = fixed_point(.25, 2.0, 40)
    root, steps = bisect(.25, 0, 2 * math.pi, 1e-3)
    b0, b1, s, sxx = line_fit(CAL_X, CAL_Y)
    law, mc = pump_uncertainty(.02, .03, 1)
    v1, v2 = solve2(1, 1, 1.2, 500, 20, 120)
    y25 = 100 * 2 ** 2.5
    c = math.log(2) / 10
    w, uw = pump(150, 10), pump(150, 10) * law
    ramp = [10 ** (i / 10 - 1) for i in range(0, 11, 10)]          # lethal rate, last minute of 10 K/min
    write_output(__file__, "a_math", [
        f"ln 10 = {math.log(10):.6f}; D = 2 min: k = {k:.4f} 1/min",
        f"  1e5 organisms after 7 min: {1e5 * 10 ** (-3.5):.2f}; again {1e5 * math.exp(-k * 7):.2f}",
        "heater power: " + ", ".join(f"{heater(t):.3f}" for t in t5),
        f"  trapezoid 5 min {area:.2f}, exact {exact:.2f} kW min, error {area - exact:.2f}, estimate {est:.2f}",
        f"  relative error {100 * (area / exact - 1):.2f} %; step 2.5: {fine:.3f}, error {fine - exact:.3f}",
        f"  exact {exact * 60 / 1000:.3f} MJ = {exact / 60:.3f} kWh",
        "tank 2 m3, 0.5 m3/h, tau 4 h, 400 -> 50 mg/L",
        f"  at 4 h {first_order(4, 400, 50, 4):.1f}; Euler 1 h {e1[4]:.1f}; to 60 mg/L {4 * math.log(35):.2f} h",
        f"  Euler 9 h: {', '.join(f'{v:.0f}' for v in e9)}",
        f"interpolation at 25: linear {linear(25, 20, 30, 400, 800):.1f}, log {loglinear(25, 20, 30, 400, 800):.1f},"
        f" exact {y25:.1f}",
        f"  bound h^2/8 y'' at 30: {100 / 8 * c * c * 800:.1f}; at 25: {100 / 8 * c * c * y25:.1f}",
        f"  table step 5: bound at 30 {25 / 8 * c * c * 800:.1f}",
        f"blend: {v1:.3f} and {v2:.3f} m3/h",
        "Newton: " + ", ".join(f"{v:.6f}" for v in nw),
        f"  share 0.25: theta {nw[-1]:.5f}, depth/diameter {depth(nw[-1]):.4f}",
        f"  bisection to 0.001: {root:.4f} after {steps} steps",
        f"  fixed point 1..5: {', '.join(f'{v:.4f}' for v in fp[1:6])}; slope {math.cos(nw[-1]):.3f}",
        f"  steps of fixed point to 1e-6: {next(i for i, v in enumerate(fp) if abs(v - nw[-1]) < 1e-6)}",
        f"  share 0.10: theta {newton(.1, 2.0)[-1]:.4f}, depth {depth(newton(.1, 2.0)[-1]):.4f}",
        f"calibration: b0 {b0:.4f} mA, b1 {b1:.6f} mA/kPa, s {s:.4f} mA, Sxx {sxx:.0f}",
        "  residuals: " + ", ".join(f"{y - b0 - b1 * x:+.3f}" for x, y in zip(CAL_X, CAL_Y)),
        f"  10.00 mA -> {(10 - b0) / b1:.1f} kPa; s/b1 = {s / b1:.2f} kPa; ideal line {(10 - 4) / .04:.0f} kPa",
        f"at least one, mean 0.1: {at_least_one(.1):.4f}; mean 2: {at_least_one(2):.4f}; 1e-6: {at_least_one(1e-6):.6e}",
        "six readings: mean {:.2f}, s {:.4f}, of the mean {:.4f} g".format(
            *spread([10.1, 9.8, 10.3, 10.0, 9.9, 10.5])),
        f"normal: within 1 s {inside(1):.4f}, within 2 s {inside(2):.4f}",
        f"Poisson, mean 2: {', '.join(f'{poisson(j, 2):.4f}' for j in range(4))};"
        f" more than two {1 - sum(poisson(j, 2) for j in range(3)):.4f}",
        f"uncertainty 2 % and 3 %: formula {100 * law:.2f} %, 200000 draws {100 * mc:.2f} %",
        f"  pump {pump(150, 10):.0f} W, standard uncertainty {pump(150, 10) * law:.0f} W",
        "  least efficiency, 750 W, at -2 to 2 u: "
        + ", ".join(f"{(w + k * uw) / 750:.3f}" for k in (-2, -1, 0, 1, 2)),
        f"lethality, ramp 10 K/min, last minute: trapezoid {trapezoid([0, 1], ramp):.2f},"
        f" exact {.9 / math.log(10):.3f} min",
        f"relative uncertainty of s from 6 readings: {100 / math.sqrt(10):.0f} %",
    ])
    save("appA-heater.csv", ["t", "P"], [[t / 5, heater(t / 5)] for t in range(101)])
    save("appA-heater-points.csv", ["t", "P"], [[t, heater(t)] for t in t5])
    save("appA-tank.csv", ["t", "c"], [[t / 5, first_order(t / 5, 400, 50, 4)] for t in range(91)])
    save("appA-euler1.csv", ["t", "c"], [[i, v] for i, v in enumerate(e1[:17])])
    save("appA-euler9.csv", ["t", "c"], [[9 * i, v] for i, v in enumerate(e9[:3])])
    save("appA-interp.csv", ["x", "y"], [[15 + i / 5, 100 * 2 ** ((15 + i / 5) / 10)] for i in range(91)])
    save("appA-survivors.csv", ["t", "N"], [[i / 10, 1e5 * 10 ** (-i / 20)] for i in range(101)])
    save("appA-cal.csv", ["x", "r"], [[x, 1000 * (y - b0 - b1 * x)] for x, y in zip(CAL_X, CAL_Y)])
    save("appA-normal.csv", ["x", "p"], [[-3.5 + i / 20, math.exp(-(-3.5 + i / 20) ** 2 / 2) / math.sqrt(2 * math.pi)]
                                         for i in range(141)])
    save("appA-depth.csv", ["h", "V"], [[depth(a), (a - math.sin(a)) / 2 / math.pi]
                                        for a in (2 * math.pi * i / 80 for i in range(81))])


if __name__ == "__main__":
    main()
