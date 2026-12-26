"""Chapter 14: fouling resistance, normalised flow and salt passage, chlorine exposure.

    python companion/ch14/ch14_ageing.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from ch14_balance import save  # noqa: E402
import ch14_projection as P  # noqa: E402


def flow_factor(A0, resistance):
    """A/A0 of a membrane with an added layer; resistance in 1/A units."""
    return 1 / (1 + A0 * resistance)


def ndp(Pf, loss, Y, cf, T, beta=1.08):
    """Mean net driving pressure (kPa) by hand: averages of the whole path."""
    mean = -math.log(1 - Y) / Y
    return Pf - loss / 2 - P.osmotic(beta * cf * mean, T)


def normalised(Q0, T0, loss0, Q1, T1, Pf=800.0, Y=.75, cf=1000.0):
    """Flow of today at the conditions of day 0; same Pf, Y, cf; the loss follows the flow."""
    loss1 = loss0 * (Q1 / Q0) ** 1.7
    n0, n1 = ndp(Pf, loss0, Y, cf, T0), ndp(Pf, loss1, Y, cf, T1)
    return Q1 * n0 / n1 * P.tcf(T0) / P.tcf(T1), n0, n1, loss1


def solver_day(T, **kw):
    """Permeate flow, salinity and path loss of the example plant at 800 kPa, 75 %."""
    q, res = P.flow_at(800, .75, 1000, T, **kw)
    t = P.totals(res)
    return q, t["cp"], 800 - t["P_out"]


def main():
    rows = ["element-by-element solution at 800 kPa gauge, 75 %, 1000 mg/L:"]
    for name, T, kw in (("day 0", 25, {}), ("17 C, unchanged membrane", 17, {}), ("17 C, flow factor 0.85", 17, dict(ff=.85))):
        q, cp, loss = solver_day(T, **kw)
        rows.append(f"{name}: permeate {q:.2f} m3/h at {cp:.1f} mg/L, path loss {loss:.0f} kPa")
    rows += ["", "normalisation by hand, day 0: 12.0 m3/h, 25 C, loss 190 kPa, permeate 22.4 mg/L"]
    for name, Q, cp in (("unit A", 9.7, 20.7), ("unit B", 8.4, 23.5)):
        QN, n0, n1, l1 = normalised(12, 25, 190, Q, 17)
        cpn = cp * Q / 12 * P.tcf(25) / P.tcf(17)
        rows.append(f"{name}: Q {Q} ({100 * (Q / 12 - 1):+.1f} %), TCF {P.tcf(17):.4f}, loss {l1:.0f}, NDP {n0:.0f} -> {n1:.0f},"
                    f" normalised {QN:.2f} ({100 * (QN / 12 - 1):+.1f} %); permeate {cp} -> {cpn:.1f} mg/L ({100 * (cpn / 22.4 - 1):+.1f} %)")
    rows.append(f"false change of salt passage 17 to 25 C if its constant is 4726 K, not 3020 K: {math.exp(1706 * (1 / 290 - 1 / 298)):.3f}")
    A0 = P.A25
    r = (1 / .85 - 1) / A0
    rows += [f"A0 {A0 * 1000:.2f} L/(m2 h MPa): membrane resistance {1 / A0:.2f} kPa m2 h/L; layer for factor 0.85: {r:.2f}",
             f"check: factor {flow_factor(A0, r):.3f}; extra pressure at 18 L/(m2 h): {18 * r:.0f} kPa",
             f"at 28 and 12 L/(m2 h): {28 * r:.0f} and {12 * r:.0f} kPa"]
    rows += ["", "free chlorine (mg/L), days to 200 and to 1000 mg h/L"]
    rows += [f"{c:5.2f} {200 / c / 24:8.1f} {1000 / c / 24:8.1f}" for c in (.05, .1, .5, 2)]
    # salt passage against flux: c_p = B c_m/(J+B)
    rows += ["", "flux, permeate conc for c_m = 2000 at 25 C"]
    rows += [f"{J:3d} {P.B25 * 2000 / (J + P.B25):6.1f}" for J in (10, 20, 30, 40)]
    rows.append(f"layer at 15 C, flux 18: {18 * r / P.tcf(15):.0f} kPa")
    save(__file__, "ageing", rows)


if __name__ == "__main__":
    main()
