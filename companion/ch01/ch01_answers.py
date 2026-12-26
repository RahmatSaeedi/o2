"""Chapter 1: worked examples and answers of the exercises.

    python companion/ch01/ch01_answers.py
"""
from __future__ import annotations

import math

from ch01_system import (at_least, limits, miss, permeate_terms, r, sample_size, treatments_left, units_from,
                         water_per_unit, weakest)
from bookdata import write_output

CLINIC = {"sterilizers": units_from(2 * 600 * .8, 0, 45 / 5), "steam": units_from(30 * 10, 20, 2.2),
          "water": units_from(2.0, .9, .015)}


def raw_with(recovery=None, steam=1.0, pump=1.0):
    """Raw water of one more unit when one input changes."""
    w = water_per_unit()
    permeate = (w["rinse"] + steam * w["steam"]) * (1 + r("permeate_loss_fraction"))
    soft = permeate / (recovery or r("first_pass_recovery")) + pump * w["pump"] + w["cooling"] + w["washer"]
    return soft * w["raw"] / w["soft"]


def hours(units, treatments):
    fixed, pt, pu, _ = permeate_terms()
    return (fixed + pt * treatments + pu * units) / r("first_pass_permeate_flow")


def main():
    out = ["example 1: " + "  ".join(f"{k} {v:.1f}" for k, v in CLINIC.items()) + "  weakest %s" % weakest(CLINIC)[0],
           f"   water for 100 units {.9 + 100 * .015:.2f} m3/d",
           f"example 2: recovery 0.60 {raw_with(.6):.2f} L, now {raw_with():.2f}",
           f"example 3: 84 treatments {limits(treatments=84)['ro']:.1f} units; hours for 434.1 {hours(434.12, 84):.2f}",
           f"ex 2: {miss(.005, 60):.4f}  {sample_size(.005, .90):.1f}",
           f"ex 3: {math.comb(8, 2)}",
           f"ex 4: steam +20 % {raw_with(steam=1.2):.2f}, pump water halved {raw_with(pump=.5):.2f}",
           f"ex 5: interval 15 min {900 * .85 / 15 * 6.8:.1f}",
           f"ex 6: 78 treatments {limits(treatments=78)['ro']:.1f}; at 367.07 units {treatments_left(367.07):.2f}",
           f"ex 7: {at_least(1, 2, .97):.4f}  {at_least(1, 2, .97) * .99:.4f}  {.97 * .99:.4f}",
           f"ex 8: mean steam of 5 and 6 machines {5 * r('steam_mean_flow_sterilizer') + r('steam_line_condensate'):.1f}"
           f" {6 * r('steam_mean_flow_sterilizer') + r('steam_line_condensate'):.1f} kg/h",
           f"      6 starts an hour {6 * r('steam_per_cycle') + r('steam_line_condensate'):.1f} kg/h",
           f"ex 9: {500 * 40:.0f} J and {500 * 8:.0f} J (kPa L = J)"]
    write_output(__file__, "e_answers", out)


if __name__ == "__main__":
    main()
