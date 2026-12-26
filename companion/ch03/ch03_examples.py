"""Chapter 3: numbers of the worked examples, the exercises and the side remarks.

    python companion/ch03/ch03_examples.py
"""
from __future__ import annotations

import math
import os
import sys

from scipy.stats import chi2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import steam  # noqa: E402
from bookdata import write_output  # noqa: E402
from ch03 import ch03_energy as E  # noqa: E402
from ch03 import ch03_plant as P  # noqa: E402


def main() -> None:
    hs, hb, hw, hk = P.enthalpies()
    wet = steam.wet(400, .97).h
    num = P.steam_from_electricity(9360, 216, 2.85, .8, .2) * (hs - hw)
    r, ur, new = P.reconcile_one([12.10, 3.00, 5.15, 2.85, .50], [.121, .03, .0515, .0285, .05], [1, -1, -1, -1, -1])
    write_output(__file__, "l_remarks", [
        f"chi-square, 3 balances, 95 %: {chi2.ppf(.95, 3):.2f}",
        f"wet steam 0.97: h {wet:.1f}; steam {num / (wet - hw):.3f} t; water balance 3.450",
        f"  difference/u {(num / (wet - hw) - 3.45) / math.hypot(.038, .041):.1f}",
        f"share of evaporation in steam energy {(hs - hb) / (hs - hw):.3f}",
        f"spreading 0.60: ratio {r / ur:.1f}; Vf -> {new[0]:.2f}, change/u {(new[0] - 12.1) / .121:.1f}",
        f"  Vc -> {new[1]:.3f}",
        f"boiler water 0.3 t warmer by 10 K: {.3 * 4.18 * 10:.1f} MJ",
        f"largest leak not excluded: {.0706 + 2 * .16:.2f} m3/day"])
    t1 = (2.85 * 20 + .8 * 95) / 3.65
    t2 = (2.05 * 20 + 1.6 * 95) / 3.65
    v = 8 / .7
    write_output(__file__, "m_examples", [
        f"feed for 8.0 m3 at 0.70: {v:.2f}; with 10.40: permeate {10.4 * .7:.2f}, short {8 - 10.4 * .7:.2f}",
        f"concentrate {v - 8:.2f} m3 at {(100 - .7 * 3) / .3:.1f} g/m3",
        f"mixing: {t1:.1f} C; return doubled {t2:.1f} C",
        f"covered hot tank: {1000 * 4.18 * 4 / 36000:.3f} kW"])
    u4 = [.1, .06, .04]
    r3 = P.reconcile_one([10, 6.1, 3.5], u4, [1, -1, -1])
    r4 = P.reconcile_one([10, 6.05, 3.85], u4, [1, -1, -1])
    p = E.pump(1, 2000, .6)
    k = dict(E.CHAMBER, load=120.0)
    h = E.condensate(hs, steam.saturated(t=134).hf, **k)[0]
    h0 = E.condensate(hs, steam.saturated(t=134).hf, **E.CHAMBER)[0]
    write_output(__file__, "n_exercises", [
        f"2: recovery {1 - 76 / 228:.4f}",
        f"3: r {r3[0]:.2f} u {r3[1]:.4f} ratio {r3[0] / r3[1]:.1f}",
        f"4: r {r4[0]:.2f} ratio {r4[0] / r4[1]:.2f} new " + ", ".join(f"{q:.3f}" for q in r4[2]),
        f"5: steady {2.85 * 3 / .2:.2f}, tau 1.5 d, after 3 d {42.75 + (3 - 42.75) * math.exp(-2):.1f}",
        f"6: inside {p[1]:.3f} K, in all {p[2]:.3f} K",
        f"7: {.09 * (hk - hw) * 1000 / 3600:.2f} kW",
        f"8: {h:.2f} against {h0:.2f} kg, ratio {h / h0:.2f}",
        f"9: in 1000, out {7 * 5 + 3 * 250}; cc needed {(1000 - 35) / 3:.1f}; Vc from salt {10 * 95 / 245:.2f}",
        f"9: or cf {785 / 10:.1f}, or cp {250 / 7:.1f}",
        f"11: tank {8.5 - 5.15 - 2.85 - .5:.2f}, RO unit {12.1 - 8.5 - 3:.2f} m3",
        f"10: {60 ** 2 / 2000:.1f} kJ/kg, {100 * 1.8 / (hs - hb):.3f} % of evaporation"])


if __name__ == "__main__":
    main()
