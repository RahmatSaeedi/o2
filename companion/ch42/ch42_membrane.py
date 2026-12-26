"""Chapter 42: is it cold or is it fouled? Pressure of the first pass brought to one condition.

    python companion/ch42/ch42_membrane.py

Lumped model: J = A_w F TCF NDP, NDP = P - dP/2 - pi_m, with the mean concentration of the
feed side and the design's polarisation factor. The design itself goes element by element.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import constant, read  # noqa: E402
from ch42_base import save  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
D = lambda k: read("design", k)                                   # noqa: E731


def tcf(t):
    k = constant("filmtec_tcf_above_25c") if t >= 25 else constant("filmtec_tcf_below_25c")
    return math.exp(k * (1 / 298.15 - 1 / (t + 273.15)))


def wall_osmotic(t):
    """Mean osmotic pressure at the wall, MPa (feed side, first pass)."""
    y = D("first_pass_permeate_flow") / (D("first_pass_feed_flow") + D("first_pass_recycle_flow"))
    c = D("first_pass_feed_tds") * -math.log(1 - y) / y
    return (D("design_polarisation_factor") * D("softened_osmotic_pressure") * c / D("softened_tds")
            * (t + 273.15) / 298.15)


def ndp(p, t):
    return p - D("first_pass_pressure_drop") / 2 - wall_osmotic(t)


def permeability(p, t, flux=None):
    """Water permeability at 25 C, L/(m2 h MPa)."""
    return (flux or D("first_pass_mean_flux")) / (tcf(t) * ndp(p, t))


def pressure(factor, t):
    """Feed pressure (MPa gauge) that keeps the permeate flow when the permeability is factor x new."""
    j = D("first_pass_mean_flux")
    return j / (D("membrane_water_permeability") * factor * tcf(t)) + D("first_pass_pressure_drop") / 2 + wall_osmotic(t)


def main():
    rows = ["design state      T    P MPa   TCF    NDP    A25    A25/new"]
    for name, key, t in (("winter, aged", "first_pass_feed_pressure_winter", 10),
                         ("summer, aged", "first_pass_feed_pressure_summer", 26)):
        a = permeability(D(key), t)
        rows.append(f"{name:14s} {t:5d}  {D(key):.4f} {tcf(t):.4f} {ndp(D(key), t):.4f} {a:.2f}  {a / D('membrane_water_permeability'):.3f}")
    rows += [f"pressure winter/summer {D('first_pass_feed_pressure_winter') / D('first_pass_feed_pressure_summer'):.3f}",
             f"mean concentration {wall_osmotic(25) / D('design_polarisation_factor') / D('softened_osmotic_pressure') * D('softened_tds'):.0f} mg/L", ""]
    a0 = None
    for name, p, t in (("start-up", 0.68, 22), ("day A", 0.90, 12), ("day B", 0.78, 21), ("exercise", 0.99, 11)):
        a = permeability(p, t)
        a0 = a0 or a
        rows.append(f"{name:9s} P {p:.2f} T {t} TCF {tcf(t):.4f} pi {wall_osmotic(t):.4f} NDP {ndp(p, t):.4f} A25 {a:.2f} change {100 * (a / a0 - 1):+.1f} %"
                    f"  P change {100 * (p / 0.68 - 1):+.1f} %")
    for name, p, t in (("day A", 0.90, 12), ("day B", 0.78, 21), ("exercise", 0.99, 11)):
        e0, e1 = 2 / ndp(0.68, 22), 2 / ndp(p, t)
        rows.append(f"gauge error 0.02 MPa: start-up {e0:.1f} %, {name} {e1:.1f} %, together {math.hypot(e0, e1):.1f} %")
    csvrows = []
    factor = 1.0
    for month in range(0, 25):
        t = 18 + 8 * math.cos(2 * math.pi * month / 12)            # month 0: warmest
        factor = 1.0 * math.exp(-0.011 * month)
        csvrows.append([month, f"{pressure(factor, t):.4f}", f"{pressure(1.0, t):.4f}", f"{100 * factor:.2f}"])
    k = next(m for m in range(25) if math.exp(-0.011 * m) <= 0.9)
    rows += ["", f"slow fouling of 1.1 % a month: 10 % lost after month {math.log(1 / .9) / .011:.1f} (first whole month {k})",
             "month, P with fouling, P clean: " + "; ".join(f"{r[0]} {r[1]} {r[2]}" for r in csvrows[::6])]
    save(__file__, "membrane", rows)
    with open(os.path.join(DATA, "ch42-membrane.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["month", "pressure", "clean", "normal"]); w.writerows(csvrows)


if __name__ == "__main__":
    main()
