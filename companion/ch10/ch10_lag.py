"""Chapter 10: lethality of a body that warms up slower than the chamber.

    python companion/ch10/ch10_lag.py
"""
from __future__ import annotations

import math
import textwrap

from ch10_lethality import (BOTTLE, D_REF, LN10, T_REF, Z_REF, lethal_rate, survivors, trapezoid,
                            write_csv)
from bookdata import publish, write_output

START, CHAMBER, TAU, HOLD = 90.0, 134.0, 1.5, 3.5       # teaching values (C, C, min, min)
AFTER = 60.0                                             # surroundings after the steam is removed
EULER = 0.5772156649


def e1(x):
    """Exponential integral: integral of exp(-s)/s from x to infinity."""
    if x <= 1.5:
        total, term = -EULER - math.log(x), 1.0
        for n in range(1, 40):
            term *= -x / n
            total -= term / n
        return total
    f = 0.0
    for n in range(200, 0, -1):                          # continued fraction
        f = n / (1 + n / (x + f))
    return math.exp(-x) / (x + f)


# [start: lag]
def body(t, tau=TAU, start=START, chamber=CHAMBER):
    """Temperature of a body with one time constant (chapter 5)."""
    return chamber - (chamber - start) * math.exp(-t / tau)


def f0_exact(t, tau=TAU, start=START, chamber=CHAMBER, z=Z_REF):
    x0 = LN10 * (chamber - start) / z
    return lethal_rate(chamber, z) * tau * (e1(x0 * math.exp(-t / tau)) - e1(x0))


def f0_steps(t, dt=0.001, **kw):
    """The same integral, added up in small steps."""
    n = round(t / dt)
    return sum(lethal_rate(body((i + 0.5) * dt, **kw)) * dt for i in range(n))
# [end: lag]


def delay(tau=TAU, start=START, chamber=CHAMBER, z=Z_REF):
    """Minutes lost by the lag, for a long hold."""
    return tau * (math.log(LN10 * (chamber - start) / z) + EULER)


def hold_for(f0, **kw):
    lo, hi = 0.0, 200.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f0_exact(mid, **kw) < f0 else (lo, mid)
    return hi


def f0_from_readings(end, start=START, hold=HOLD):
    """F0 when the time constant is found from the readings at the start and at the end."""
    tau = hold / math.log((CHAMBER - start) / (CHAMBER - end))
    return tau, f0_exact(hold, tau=tau, start=start)


def cooling(t_end, tau=TAU, after=AFTER, dt=0.001):
    return sum(lethal_rate(after + (t_end - after) * math.exp(-(i + .5) * dt / tau)) * dt
               for i in range(round(6 * tau / dt)))


def main() -> None:
    end, f = body(HOLD), f0_exact(HOLD)
    slope = (end - AFTER) / TAU
    x0 = LN10 * (CHAMBER - START) / Z_REF
    chamber_f0 = HOLD * lethal_rate(CHAMBER)
    rec = [(t / 2, body(t / 2)) for t in range(8)]
    red = f / D_REF
    left5 = survivors(1e5, f, D_REF)
    write_output(__file__, "d_lag", [row for text in [
        f"chamber {CHAMBER} C, body from {START} C, time constant {TAU} min, hold {HOLD} min",
        f"F0 from the chamber {chamber_f0:.2f}; of the body {f:.3f} (exact), {f0_steps(HOLD):.3f} (steps),"
        f" ratio {f / chamber_f0:.3f}",
        *[f"  t {t:3.1f}  T {T:6.2f}  L {lethal_rate(T):7.3f}  F0 so far {f0_exact(t) if t else 0:7.3f}"
          for t, T in rec],
        f"trapezoid of these eight rows: {trapezoid(rec):.3f}",
        f"xi0 {x0:.3f}, xi at the end {x0 * math.exp(-HOLD / TAU):.4f}, E1 {e1(x0 * math.exp(-HOLD / TAU)):.4f},"
        f" E1(xi0) {e1(x0):.2e}",
        f"delay {delay():.3f} min = {delay() / TAU:.3f} time constants",
        f"cooling adds {cooling(end):.2f} (steps), {lethal_rate(end) * Z_REF / LN10 / slope:.2f} (straight line);"
        f" slope {slope:.1f} C/min",
        f"log reduction {red:.2f}: 1000 spores -> {survivors(1000, f, D_REF):.4f};"
        f" needed {9 * D_REF} min",
        f"1e5 spores on the body: {left5:.2f} left, no growth {100 * math.exp(-left5):.1f} %;"
        f" in the chamber {survivors(1e5, chamber_f0, D_REF):.1e}",
        *[f"hold for F0 {x}: {hold_for(x):.2f} min (long-hold formula {delay() + x / lethal_rate(CHAMBER):.2f})"
          for x in (13.5, 15, 30, 58.5)],
        *[f"at {t} min: exact {f0_exact(t):.2f}, long-hold formula {lethal_rate(CHAMBER) * (t - delay()):.2f}"
          for t in (3.5, 5, 6, 7)],
        f"hold for F0 13.5 with time constant 3 min: {hold_for(13.5, tau=3):.2f}",
        *["readings: start {} C, end {:.2f} C: tau {:.2f}, F0 {:.2f}".format(s, end + x, *f0_from_readings(end + x, s))
          for s, x in ((90, -1), (90, 0), (90, 1), (60, 0), (100, 0), (100, 1))],
        f"a body at the end temperature from the start: F0 {HOLD * lethal_rate(end):.1f}",
        f"10 mm steel rod: {3.76e6 * .01 / 4 / 8000:.2f} s at 8000 W/(m2 K);"
        f" 90 s needs {3.76e6 * .01 / 4 / 90:.0f} W/(m2 K)",
        f"setting 135.5 C: body at 134 C after {TAU * math.log(45.5 / 1.5):.2f} min;"
        f" F0 then {f0_exact(TAU * math.log(45.5 / 1.5), chamber=135.5):.1f},"
        f" after 3 min more {f0_exact(TAU * math.log(45.5 / 1.5) + 3, chamber=135.5):.1f}",
        "time constants 0.5, 1, 1.5, 2, 3 min at 3.5 min hold:",
        *[f"  tau {x}: end {body(HOLD, tau=x):.1f} C, F0 {f0_exact(HOLD, tau=x):.2f}, delay {delay(tau=x):.2f}"
          for x in (.25, .5, 1, 1.5, 2, 3)],
        f"example: tau 2, chamber 121.1 from 40 C: delay {delay(2, 40, 121.1):.2f} min, exact hold for 15:"
        f" {hold_for(15, tau=2, start=40, chamber=121.1):.2f}",
        f"D 1.0 and 2.0: 1000 spores -> {survivors(1000, f, 1.0):.2g}, {survivors(1000, f, 2.0):.2g}",
        f"start 80 and 100 C: F0 {f0_exact(HOLD, start=80):.2f}, {f0_exact(HOLD, start=100):.2f}",
    ] for row in textwrap.wrap(text, 76, subsequent_indent="    ", drop_whitespace=False)])
    rows = []
    for i in range(0, 111):
        t = i / 20
        inside = t <= HOLD
        T = body(t) if inside else AFTER + (end - AFTER) * math.exp(-(t - HOLD) / TAU)
        rows.append((t, T, max(f0_exact(t), 1e-3) if inside and t else (1e-3 if not t else f),
                     lethal_rate(CHAMBER) * min(t, HOLD) or 1e-3))
    write_csv("ch10-lag.csv", ["t", "T", "body", "chamber"], rows)
    rec_ = dict(tag="computed", source="companion/ch10/ch10_lag.py", retrieved="2026-12-25")
    publish("ch10", {
        "lethal_rate_at_134": dict(value=round(lethal_rate(134), 3), unit="", note="10^((134-121.1)/10)", **rec_),
        "f0_of_3_min_at_134": dict(value=round(3 * lethal_rate(134), 1), unit="min",
                                   note="square cycle, reference 121.1 C, z 10 C", **rec_),
        "f0_of_15_min_at_121": dict(value=round(15 * lethal_rate(121), 1), unit="min",
                                    note="square cycle, reference 121.1 C, z 10 C", **rec_),
        "f0_example_slow_instrument": dict(value=round(f, 2), unit="min",
                                           note="teaching example: 134 C for 3.5 min, tau 1.5 min, from 90 C", **rec_),
    })


if __name__ == "__main__":
    main()
