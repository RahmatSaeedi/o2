"""Chapter 2: worked examples 1 to 3 and answers of the exercises."""
from __future__ import annotations

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bookdata import constant, write_output             # noqa: E402
from ch02_boiler import INPUTS, hour_mean, interpolate, propagate, steam_flow      # noqa: E402
from ch02_methods import drain_time, fixed_point, lethal_exact, newton, trapezoid, volume   # noqa: E402
from steam import liquid, p_sat, saturated              # noqa: E402


def feed_temperature_for_lower_limit(target=15.0):
    """Feed temperature at which m - 2u reaches the target, by halving."""
    def low(t):
        inp = dict(INPUTS, h_feed=(liquid(101.325, t).h, 8.4, ""))
        m, u, _ = propagate(steam_flow, inp)
        return m - 2 * u - target
    a, b = 15.0, 90.0
    while b - a > 1e-6:
        c = (a + b) / 2
        a, b = (c, b) if low(c) < 0 else (a, c)
    m, u, _ = propagate(steam_flow, dict(INPUTS, h_feed=(liquid(101.325, a).h, 8.4, "")))
    return a, m, u


def main():
    area, hole = 0.20, math.pi * 0.006 ** 2 / 4
    t = drain_time(area, hole, 0.5, 0.62)
    out = [f"ex1 hole {hole * 1e6:.2f} mm2, ratio {area / hole:.0f}, sqrt {math.sqrt(1 / constant('standard_gravity')):.4f}",
           f"    t = {t:.0f} s = {t / 60:.1f} min; constant start speed {t / 2 / 60:.1f} min",
           f"    d +-0.2 mm: {200 * 0.2 / 6:.1f} % = {t / 60 * 2 * 0.2 / 6:.1f} min"]
    temps = [111.1, 118.1, 121.1, 121.1, 121.1, 118.1, 111.1]
    rate = [10 ** ((x - 121.1) / 10) for x in temps]
    a = trapezoid(list(range(7)), rate)
    out += ["ex2 " + " ".join(f"{r:.3f}" for r in rate), f"    area {a:.2f} min; factor for 1 C {10 ** -0.1:.3f} -> {a * 10 ** -.1:.2f}",
            f"    exact {lethal_exact(temps):.2f} -> {lethal_exact(temps) * 10 ** -.1:.2f} min"]
    tf, m, u = feed_temperature_for_lower_limit()
    out += [f"ex3 feed {tf:.1f} C, m = {m:.2f}, 2u = {2 * u:.2f}"]
    out += [f"1) 3.5 MPa = 3500 kPa; 250 L/h x 0.998 / 3600 = {250 * .998 / 3600:.4f} kg/s"]
    s150, s200 = saturated(p=150), saturated(p=200)
    for pa in (91, 81):
        p = 100 + pa
        q = (s150, s200)
        out += [f"2) p = {p}: linear {interpolate(p, 150, q[0].t, 200, q[1].t):.2f}, exact {saturated(p=p).t:.2f}"]
    out += [f"4) V -8 %: power {0.92 ** 2:.3f}, time x {0.92 ** -2:.3f}"]
    k = math.log(0.8 / 0.3) / 4
    out += [f"5) k = {k:.4f} 1/h, half life {math.log(2) / k:.2f} h, to 0.05: {math.log(16) / k:.1f} h"]
    lo, hi = saturated(p=300), saturated(p=350)
    h325 = (lo.hg + hi.hg) / 2
    curv = (saturated(p=250).hg - 2 * lo.hg + hi.hg) / 2500
    out += [f"6) hg(325) {h325:.2f}, exact {saturated(p=325).hg:.2f}, bound {abs(curv) * 2500 / 8:.2f}"
            f" (rows {saturated(p=250).hg:.1f} {lo.hg:.1f} {hi.hg:.1f})"]
    g = lambda r: math.sqrt(0.060 / (math.pi * (0.5 + 4 * r / 3)))          # noqa: E731
    out += ["7) " + " ".join(f"{1000 * r:.2f}" for r in fixed_point(g, 0.16, 5)) + f" volume {volume(fixed_point(g, .16, 30)[-1], .5):.5f}"]
    u8 = math.hypot(hour_mean()[1], .2)
    out += [f"8) diff {14.80 - 14.6:.2f}, u {u8:.2f}, ratio {.2 / u8:.2f}, clear only above {2 * u8:.2f};"
            f" heat loss forgotten: {3600 * .47 / 2660.4:.2f} kg/h"]
    tau = 9.274
    out += [f"9) after 3 h {20 + 112.5 * math.exp(-3 / tau):.1f} C, 100 C after {tau * math.log(112.5 / 80):.2f} h;"
            f" with G half, 1 h: {20 + 112.5 * math.exp(-1 / (2 * tau)):.1f};"
            f" gauge pressure at 91 kPa: {p_sat(100) - 91:.1f} kPa at 100 C, {p_sat(101.4) - 91:.1f} at 101.4 C;"
            f" water boils at {saturated(p=91).t:.1f} C"]
    m = 3600 * (18 * (385 / 400) ** 2 - 0.6) / 2660.4
    out += [f"10) leaflet {18 * 3600 / 2256.5:.1f}, P = {18 * (385 / 400) ** 2:.2f}, m = {m:.2f}, U = {.05 * m:.2f}, low {.95 * m:.2f}"]
    out += [f"11) d 2 %, h 1 %: {math.sqrt((2 * 2) ** 2 + (.5 * 1) ** 2):.1f} %"]
    out += [f"self: p at 130 C {interpolate(130, 127.41, 250, 133.53, 300):.0f} (exact {p_sat(130):.1f});"
            f" cos: {' '.join(f'{x:.3f}' for x in fixed_point(math.cos, .7, 3))}; d 1 %, u 3 %: {math.hypot(2, 3):.1f} %;"]
    out += [f"cells 1-0.99^100 = {1 - .99 ** 100:.2f}; V for 15 kg/h {400 * math.sqrt((15 * 2660.4 / 3600 + .47) / 12):.1f}"]
    import textwrap
    write_output(__file__, "c_answers", [w for s in out for w in textwrap.wrap(s, 76, subsequent_indent="    ")])
    assert newton


if __name__ == "__main__":
    main()
