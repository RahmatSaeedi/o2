"""Chapter 5, lesson e: laminar film condensation of steam on a vertical surface (Nusselt).

    python companion/ch05/ch05_film.py
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from ch05_steady import CSV, G, K0, WATER, interp, write_output  # noqa: E402
from steam import liquid, p_sat, saturated  # noqa: E402

ROD = 0.15          # m, height of the test rods


# [start: film]
def film(t_sat, t_wall, height):
    """Film thickness at the bottom (m), local and mean coefficient (W/m2K)."""
    s = saturated(t=t_sat)
    tf = (t_sat + t_wall) / 2                       # liquid at the mean film temperature
    k, nu = (interp(WATER, tf + K0, c) for c in ("k", "nu"))
    rho = 1 / liquid(p_sat(t_sat), tf).v
    drop = t_sat - t_wall
    delta = (4 * nu * k * drop * height / (G * (rho - 1 / s.vg) * s.hfg * 1000)) ** 0.25
    return delta, k / delta, 4 / 3 * k / delta
# [end: film]


def main():
    s = saturated(t=134)
    tf = 129.0
    out = [f"steam 134 C: p = {s.p:.2f} kPa, hfg = {s.hfg:.2f} kJ/kg, rho_v = {1 / s.vg:.4f}",
           f"liquid at 129 C: rho = {1 / liquid(s.p, tf).v:.2f}, cp = {liquid(s.p, tf).cp:.4f},"
           f" k = {interp(WATER, tf + K0, 'k'):.4f}, nu = {interp(WATER, tf + K0, 'nu'):.4e}",
           "drop K   delta mm   h bottom   h mean   flux kW/m2  condensate g/s per m width"]
    for d in (1, 2, 5, 10, 20, 50, 100):
        delta, hx, hm = film(134, 134 - d, ROD)
        gam = hm * d * ROD / (s.hfg * 1000)
        out.append(f"{d:5d} {1000 * delta:10.4f} {hx:10.0f} {hm:9.0f} {hm * d / 1000:10.1f}"
                   f" {1000 * gam:12.2f}")
    delta, hx, hm = film(134, 124, ROD)
    gam = hm * 10 * ROD / (s.hfg * 1000)
    mu = interp(WATER, tf + K0, "nu") / liquid(s.p, tf).v
    for d in (1, 10, 100):                      # film Reynolds number of the source, G/mu
        tm, h = 134 - d / 2, film(134, 134 - d, ROD)[2]
        m = interp(WATER, tm + K0, "nu") / liquid(s.p, tm).v
        out.append(f"drop {d} K: G/mu = {h * d * ROD / (s.hfg * 1000) / m:.1f}")
    out += [f"film Reynolds number 4 G/mu = {4 * gam / mu:.0f}",
            f"sensible share cp dT/hfg = {liquid(s.p, tf).cp * 10 / s.hfg:.4f}",
            f"mean surface speed of the film: {G * delta**2 / (2 * interp(WATER, tf + K0, 'nu')):.3f} m/s",
            f"height 0.6 m, 10 K: h mean = {film(134, 124, .6)[2]:.0f}"]
    # force of 1 % air (by mass): coefficient halved in the source's warning
    out.append(f"halved by 1 % air: {hm / 2:.0f}")
    write_output(__file__, "b_film", out)
    with open(os.path.join(CSV, "ch05-film.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("drop,h,half\n")
        for i in range(1, 101):
            h = film(134, 134 - i, ROD)[2]
            fh.write(f"{i},{h / 1000:.4f},{h / 2000:.4f}\n")


if __name__ == "__main__":
    main()
