"""Chapter 34: numbers of the worked examples and exercises.

    python companion/ch34/ch34_examples.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ch34_door as do  # noqa: E402
import ch34_life as li  # noqa: E402
import ch34_vessel as ve  # noqa: E402
import steam  # noqa: E402


def small(d, length, p):
    r = d / 2 + 1
    ti = ve.wall_inside(p, r, 115, .85)
    pe = p + .101325
    f = lambda t: ve.collapse(t, d + 2 + 2 * t, length) / 3   # noqa: E731
    te = ve.bisect(lambda t: f(t) - pe, .5, 30)
    return ti, pe, te, f


def main():
    out = ["saturation temperature at 401.3 kPa absolute: %.2f C; at 0.3 MPa gauge in Herat (390.75): %.2f C" % (steam.t_sat(401.325), steam.t_sat(390.75)),
           "supply 400 kPa absolute: gauge %.2f in Herat, %.2f in Kabul" % (400 - 90.75, 400 - (304.2 - ve.g("exposure_pressure_gauge_kabul")))]
    ti, pe, te, f = small(500, 700, .25)
    out += ["example 1: inside %.3f, outside pressure %.4f, wall %.3f, with allowance %.3f; allowed 3 mm %.4f, 4 mm %.4f, corroded 5 mm (6): %.4f"
            % (ti, pe, te, te + 1, f(3), f(4), f(5))]
    x = 4 / 510
    out.append("  4 mm: do 510, t/do %.6f, ^2.5 %.4e, l/do %.4f, correction %.4f, collapse %.4f" % (x, x ** 2.5, 700 / 510, .45 * math.sqrt(x), 3 * f(4)))
    pk = ve.g("exposure_pressure_gauge_kabul") / 1000
    atk = .3042 - pk
    share = do.bar_shares((0,))[1]
    out.append("example 2 Kabul: atmosphere %.4f; door %.5f MPa -> %.2f kN, per bar %.3f, one lost %.3f; outside %.4f; vacuum on the door %.4f (Herat %.4f)"
               % (atk, pk, pk * math.pi / 4 * 1000, pk * math.pi / 48 * 1000, share * pk * math.pi / 48 * 1000, .3 + atk, atk - .01, .08075))
    out.append("  share %.3f: shear %.1f, bending %.1f, combined %.1f MPa; force that gives 115 MPa: %.2f kN" % (
        (share,) + do.bar(share * pk * math.pi / 48 * 1e6) + (115 / do.bar(1000.0)[2],)))
    for le in (1950, 975, 2700):
        w = ve.wall_outside(ve.results()["pe"], le)
        out.append("example 3 length %d: %.3f mm + 1 -> %d; allowed with 7 mm %.4f" % (le, w, ve.next_plate(w + 1), ve.collapse(7, 966, le) / 3))
    out += ["ex 1: 0.21345 MPa on 1.05 m: %.2f kN, ratio %.4f" % (.21345 * math.pi / 4 * 1050 ** 2 / 1000, 1.05 ** 2),
            "ex 4: 2^0.4 = %.4f; wall for twice the length %.3f of %.3f" % (2 ** .4, ve.wall_outside(.40132, 2700), ve.wall_outside(.40132)),
            "ex 6: bar 30 mm: equal %.1f, %.1f, %.1f; one lost %.1f, %.1f, %.1f" % (do.bar(19635, 30) + do.bar(29452, 30)),
            "ex 7: life at 120 MPa %.3e, at 60 %.3e; used %.4f; x3 %.3f" % (li.life(120, "F"), li.life(60, "F"), li.damage([(120, 5e4), (60, 1.5e5)], "F"), 3 * li.damage([(120, 5e4), (60, 1.5e5)], "F")),
            "ex 9: 6 mm plate, one ring: allowed %.4f; without ring %.4f" % (ve.collapse(5, 962, 675) / 3, ve.collapse(5, 962, 1350) / 3),
            "   masses: 8 mm %.1f kg, 6 mm %.1f kg" % (7980 * math.pi * .958 * .008 * 1.35, 7980 * math.pi * .956 * .006 * 1.35),
            "ex 10: jacket test pressure with evacuated chamber (10 kPa) for 0.40132: %.4f gauge; for 1.3 times: %.4f" % (.40132 - .08075, 1.3 * .40132 - .08075)]
    ve.write_output(__file__, "m_examples", out)


if __name__ == "__main__":
    main()
