"""Chapter 2: small numerical methods, each on one small example."""
from __future__ import annotations

import csv
import math
import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bookdata import ROOT, constant, write_output          # noqa: E402
from steam import saturated                                # noqa: E402

G = constant("standard_gravity")
V_VESSEL, L_VESSEL = 0.040, 0.40          # m3, m


# [start: fixed]
def fixed_point(g, x, steps):
    """x, g(x), g(g(x)), ..."""
    out = [x]
    for _ in range(steps):
        out.append(g(out[-1]))
    return out
# [end: fixed]


def newton(f, df, x, steps):
    return fixed_point(lambda r: r - f(r) / df(r), x, steps)


def bisect(f, a, b, steps):
    rows = []
    for _ in range(steps):
        m = (a + b) / 2
        rows.append((a, b, m))
        a, b = (m, b) if f(a) * f(m) > 0 else (a, m)
    return rows


def volume(r, length=L_VESSEL):
    return math.pi * r ** 2 * length + 4 / 3 * math.pi * r ** 3


def good(r):
    return math.sqrt(V_VESSEL / (math.pi * (L_VESSEL + 4 * r / 3)))


def bad(r):
    return 0.75 * (V_VESSEL / (math.pi * r ** 2) - L_VESSEL)


# [start: trapezoid]
def trapezoid(t, y):
    """Area under straight pieces between the readings."""
    return sum((t[i + 1] - t[i]) * (y[i] + y[i + 1]) / 2 for i in range(len(t) - 1))
# [end: trapezoid]


# [start: euler]
def euler(rate, y, t_end, n):
    """dy/dt = rate(y), n equal steps."""
    dt = t_end / n
    for _ in range(n):
        y += rate(y) * dt
    return y
# [end: euler]


def drain_time(area, hole, height, cd=1.0):
    return area / (cd * hole) * math.sqrt(2 * height / G)


FLOW_T = [0, 10, 20, 30, 40, 50, 60]          # min
FLOW_Y = [4, 12, 18, 20, 18, 9, 2]           # L/min


def storage(t, y, use):
    """Lowest and highest content of a tank against its start (inflow straight between readings)."""
    level, seen = 0.0, [(0.0, 0.0)]
    for i in range(len(t) - 1):
        dt, a, b = t[i + 1] - t[i], y[i] - use, y[i + 1] - use
        if a * b < 0:                                      # the inflow crosses the use line
            s = dt * a / (a - b)
            seen.append((t[i] + s, level + a * s / 2))
        level += dt * (a + b) / 2
        seen.append((t[i + 1], level))
    return min(seen, key=lambda p: p[1]), max(seen, key=lambda p: p[1])


def lethal_exact(temps):
    """Equivalent minutes at 121.1 C, temperature straight between readings one minute apart."""
    total = 0.0
    for a, b in zip(temps, temps[1:]):
        la, lb = 10 ** ((a - 121.1) / 10), 10 ** ((b - 121.1) / 10)
        total += la if a == b else 10 * (lb - la) / (math.log(10) * (b - a))
    return total


def main():
    ra = fixed_point(good, 0.15, 5)
    rb = fixed_point(bad, 0.15, 3)
    f = lambda r: volume(r) - V_VESSEL                                             # noqa: E731
    df = lambda r: 2 * math.pi * r * L_VESSEL + 4 * math.pi * r * r                # noqa: E731
    root = newton(f, df, 0.15, 20)[-1]
    e = 1e-6
    slope = lambda g: (g(root + e) - g(root - e)) / (2 * e)                        # noqa: E731
    lines = ["root r = %.6f m, diameter %.1f mm, volume %.6f m3" % (root, 2000 * root, volume(root)),
             "good arrangement: " + "  ".join(f"{1000 * r:.2f}" for r in ra) + f" mm; slope {slope(good):.3f}",
             "bad arrangement:  " + "  ".join(f"{1000 * r:.1f}" for r in rb) + f" mm; slope {slope(bad):.2f}",
             "Newton: " + "  ".join(f"{1000 * r:.4f}" for r in newton(f, df, 0.15, 3)) + " mm"]
    lines += [f"bisection {1000 * a:.2f} {1000 * b:.2f} mid {1000 * m:.2f} f(mid) = {1000 * f(m):+.3f} L"
              for a, b, m in bisect(f, 0.14, 0.15, 6)]
    lines += [f"area under flow readings {trapezoid(FLOW_T, FLOW_Y):.0f} L; left sum "
              f"{sum(10 * y for y in FLOW_Y[:-1]):.0f} L"]
    low, high = storage(FLOW_T, FLOW_Y, 10)
    lines += [f"tank, use 10 L/min: lowest {low[1]:.1f} L at {low[0]:.1f} min, highest {high[1]:.1f} L at {high[0]:.1f} min,"
              f" span {high[1] - low[1]:.0f} L"]
    k = math.log(2) / 5
    lines += [f"chlorine: k = {k:.4f} 1/h, tau = {1 / k:.2f} h, 1.0 -> 0.01 mg/L in {math.log(100) / k:.1f} h,"
              f" one decade {math.log(10) / k:.1f} h"]
    c = 1.0 * 0.5 ** (12 / 5)
    lines += [f"after 12 h: {c:.3f} mg/L"]
    for n in (1, 4, 24, 240):
        lines.append(f"Euler, 12 h in {n} steps: {euler(lambda y: -k * y, 1.0, 12.0, n):.4f} (exact {math.exp(-12 * k):.4f})")
    a, b = 0.50 * 0.40, math.pi * 0.006 ** 2 / 4
    lines += [f"drain: speed at 0.5 m {math.sqrt(2 * G * 0.5):.2f} m/s, time {drain_time(a, b, 0.5):.0f} s,"
              f" with 0.62: {drain_time(a, b, 0.5, 0.62):.0f} s = {drain_time(a, b, 0.5, 0.62) / 60:.1f} min;"
              f" constant speed {a * 0.5 / (b * math.sqrt(2 * G * 0.5)):.0f} s"]
    lo, hi, x = saturated(p=250), saturated(p=300), saturated(p=291)
    t_lin = lo.t + (hi.t - lo.t) * 41 / 50
    t_log = lo.t + (hi.t - lo.t) * math.log(291 / 250) / math.log(300 / 250)
    mid = saturated(p=275).t
    b2, b0 = saturated(p=350), saturated(p=200)
    curv = (lo.t - 2 * hi.t + b2.t) / 50 ** 2
    curv0 = (b0.t - 2 * lo.t + hi.t) / 50 ** 2
    lines += [f"T_sat: 250 {lo.t:.2f}, 300 {hi.t:.2f}, linear at 291 {t_lin:.2f}, in ln p {t_log:.3f}, exact {x.t:.3f}",
              f"error bound 50^2/8*|T''| = {2500 / 8 * abs(curv):.3f} (T'' = {curv:.2e} at 300), {2500 / 8 * abs(curv0):.3f} (T'' = {curv0:.2e} at 250);"
              f" real error at 275: {mid - (lo.t + hi.t) / 2:.3f}, at 291: {x.t - t_lin:.3f}"]
    far = saturated(p=400)
    ext = lo.t + (hi.t - lo.t) * 150 / 50
    lines += [f"extrapolated to 400 kPa: {ext:.2f}, exact {far.t:.2f}"]
    sg = lo.vg + (hi.vg - lo.vg) * 41 / 50
    lines += [f"v_g: 250 {lo.vg:.4f}, 300 {hi.vg:.4f}, linear {sg:.4f}, 1/p {1 / (1 / lo.vg + (1 / hi.vg - 1 / lo.vg) * .82):.4f},"
              f" exact {x.vg:.4f}"]
    lines += [f"p {p}: t {saturated(p=p).t:.2f} hf {saturated(p=p).hf:.1f} hfg {saturated(p=p).hfg:.1f}"
              f" hg {saturated(p=p).hg:.1f} vg {saturated(p=p).vg:.4f}" for p in (100, 150, 200, 250, 300, 350, 400)]
    temps = [111.1, 118.1, 121.1, 121.1, 121.1, 118.1, 111.1]
    rate = [10 ** ((t - 121.1) / 10) for t in temps]
    lines += ["lethal rate " + " ".join(f"{r:.3f}" for r in rate) + f"; area {trapezoid(list(range(7)), rate):.2f} min;"
              f" exact for straight temperature {lethal_exact(temps):.2f} min"]
    write_output(__file__, "b_methods", [w for s in lines for w in textwrap.wrap(s, 76, subsequent_indent="    ")])
    figures(root, k)


def table(name, head, rows):
    with open(os.path.join(ROOT, "diagrams", "data", f"ch02-{name}.csv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(head)
        w.writerows([[f"{v:.6g}" for v in r] for r in rows])


def figures(root, k):
    import ch02_boiler as b
    table("chlorine", ["t", "c"], [(t, math.exp(-k * t)) for t in range(0, 41)])
    table("powers", ["x", "half", "one", "two", "four"],
          [(x / 100, (x / 100) ** .5, x / 100, (x / 100) ** 2, (x / 100) ** 4) for x in range(80, 121, 2)])
    table("cobweb", ["r", "good", "bad"],
          [(r / 10, 1000 * good(r / 1e4), 1000 * bad(r / 1e4)) for r in range(1300, 1601, 20)])
    tau, _, _ = b.cooling()
    table("cooling", ["t", "T"], [(t / 2, 20 + 112.5 * math.exp(-t / 2 / tau)) for t in range(0, 61)])
    tab = [saturated(p=p) for p in range(50, 401, 5)]
    table("tsat", ["p", "t"], [(s.p, s.t) for s in tab])
    s = b.sample(b.steam_flow, b.INPUTS)
    w = 0.1
    rows = [(x0 / 10, sum(x0 / 10 <= v < x0 / 10 + w for v in s) / len(s) / w) for x0 in range(133, 164)]
    m, u, _ = b.propagate(b.steam_flow, b.INPUTS)
    curve = lambda x: math.exp(-((x - m) / u) ** 2 / 2) / u / math.sqrt(2 * math.pi)          # noqa: E731
    table("draws", ["x0", "x", "low", "high", "n"],
          [(x, x + w / 2, d if x < 14.95 else 0, d if x > 14.95 else 0, curve(x + w / 2)) for x, d in rows])


if __name__ == "__main__":
    main()
