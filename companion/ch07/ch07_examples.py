"""Chapter 7: worked examples, exercises and the smaller numbers of the text.

    python companion/ch07/ch07_examples.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import steam  # noqa: E402
import ch07_corrosion as cor  # noqa: E402
import ch07_strength as st  # noqa: E402

MMY = 1000 * cor.YEAR


def pickup(rho, r_mm_year, d, length, flow_m3h):
    """Metal in the water (mg/L) from a pipe that loses r mm/year."""
    return rho * r_mm_year / 1000 * math.pi * d * length / (8766 * flow_m3h) * 1000


def main():
    out = []
    say = lambda s, *a: out.append(s % a)                                     # noqa: E731
    say("one steel wall, gap 0.02 mm, 1e-3 A/m2: oxygen reaches %.2f mm", cor.crevice_depth(.25, 2e-5, 1e-3, 1) * 1000)
    say("groove after 350 rinses, 20 mg/L, 1 %% drained: %.0f mg/L", cor.puddle(20, .01, 350))
    say("copper pipe 25 mm, 50 m, 0.01 mm/year, 200 L/h: %.3f mg/L", pickup(8900, .01, .025, 50, .2))
    say("temperature difference for 200 MPa: %.1f K", 200 / (st.E_MOD * st.ALPHA))
    say("force on the door: %.0f N", math.pi / 4 * .5 ** 2 * st.gauge_mpa() * 1e6)
    say("range 80.9: thermal %.0f", st.thermal(20))
    say("ratio of the two seams: %.1f", 8 * 1.52e12 / 1.6e11)
    say("carbide: %.2f kg Cr per kg C", 23 * 51.996 / (6 * 12.011))
    # example 1: carbon steel tank
    i = cor.oxygen_limited(4 / 32, .3e-3)
    r = cor.rate(i, cor.M_FE / 2, cor.RHO_FE) * MMY
    say("exm tank: i %.3f A/m2, r %.3f mm/year, 3 mm in %.1f years", i, r, 3 / r)
    say("exm tank, 0.01 mg/L: %.5f mm/year", r * .01 / 4)
    f = cor.diffusion_ratio(25, 70)
    say("exm tank at 70 C: diffusion %.2f times, %.2f mm/year, %.1f years", f, r * f, 3 / r / f)
    say("one steel wall, 1e-3 A/m2, gap 2 mm: %.1f mm; 2.5e-4 A/m2, gap 0.02 mm: %.1f mm",
        cor.crevice_depth(.25, 2e-3, 1e-3, 1) * 1000, cor.crevice_depth(.25, 2e-5, 2.5e-4, 1) * 1000)
    say("salt left per filling: %.0f before, %.0f after", .99 * 20 / .01, .5 * 1 / .5)
    # example 2: small vessel at 121 C
    p = steam.saturated(t=121).p
    s = st.hoop((p - st.P_ATM) / 1000, 300, 2)
    th = st.thermal(25)
    say("exm vessel: p %.1f kPa abs, %.1f gauge, hoop %.2f, thermal %.0f, range %.1f", p, p - st.P_ATM, s, th, th + s)
    for c, k in (("F", 1), ("D", 1), ("W", 2)):
        n = st.cycles_to_failure(k * (th + s), c)
        say("exm vessel class %s: %.3g cycles, %.0f years at 2500", c, n, n / 2500)
    # example 3: groove
    say("exm groove: 35/250 = %.2f; no drainage: %.1f fillings", 35 / 250, 250 / 35)
    say("exm groove: gap 0.1 mm, one wall: %.1f mm; two walls %.1f mm",
        cor.crevice_depth(.25, 1e-4, 1e-3, 1) * 1000, cor.crevice_depth(.25, 1e-4, 1e-3, 2) * 1000)
    # exercises
    say("exr 1: 0.1 mm/year of 304L is %.4f A/m2", .1 / (cor.rate(1, cor.equivalent_alloy(), cor.RHO_SS) * MMY))
    say("exr 2: pit 1.5 mm %.1f h", cor.pit_time(1.5e-3) / 3600)
    say("exr 3: PREN %.1f", cor.pren(22, 3.1, .17))
    say("exr 4: ratio 20: %.1f mm/year", .4520 * 21)
    say("exr 5: 6 m, 60 K: %.2f mm; held %.0f MPa", st.ALPHA * 6000 * 60, st.thermal(60))
    say("exr 6: d 800, 4 mm: %.1f MPa; t min %.2f mm", st.hoop(st.gauge_mpa(), 800, 4), st.gauge_mpa() * 800 / 220)
    big = st.cycles_to_failure(st.thermal(80) + st.hoop(st.gauge_mpa()), "D")
    say("exr 7: range %.1f, N %.4g; damage %.5f + %.5f; life %.0f years", st.thermal(80) + st.hoop(st.gauge_mpa()), big,
        3000 / 499600, 300 / big, 1 / (3000 / 499600 + 300 / big))
    say("exr 8: 1000 h at 140 C is %.0f h at 90 C (116 all the way) or %.2f x %.2f -> %.0f h (82 below 111 C)",
        1000 * st.life_ratio(116e3, 140, 90), st.life_ratio(116e3, 140, 111), st.life_ratio(82e3, 111, 90),
        1000 * st.life_ratio_two(140, 90))
    say("exr 9: pH at 30 mg/L CO2 %.2f", cor.ph_co2(30)[1])
    say("self tests: slope for 5 mm in 1 m %.2f %%; 0.8^-3 = %.2f", math.pi * 5 / 10, .8 ** -3)
    cor.write_output(__file__, "j_examples", out)


if __name__ == "__main__":
    main()
