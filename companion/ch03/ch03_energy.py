"""Chapter 3: energy terms per kilogram, pumps, and the heating of a small chamber.

    python companion/ch03/ch03_energy.py
"""
from __future__ import annotations

import math
import os
import sys

from scipy.integrate import solve_ivp

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import steam  # noqa: E402
from bookdata import constant, write_output  # noqa: E402

G = constant("standard_gravity")
CP_WATER, RHO = 4.18, 1000.0            # kJ/(kg K), kg/m3: rounded, for hand work
CHAMBER = dict(metal=300.0, load=60.0, c=0.50, t0=20.0, t1=134.0, volume=0.60, loss_kw=3.0, minutes=10.0)


def per_kg():
    """kJ/kg of each term."""
    s = steam.saturated(p=400)
    return [("height, 10 m", G * 10 / 1000), ("speed, water 2 m/s", 2 ** 2 / 2000),
            ("speed, steam 30 m/s", 30 ** 2 / 2000), ("pressure, water 1.5 MPa", 1.5e6 / RHO / 1000),
            ("heating water 10 K", CP_WATER * 10), ("evaporation at 400 kPa", s.hfg)]


def pump(flow_m3h, dp_kpa, eff):
    """Shaft power (kW), warming inside the pump and in all (K)."""
    w = dp_kpa / RHO / eff                                   # kJ/kg
    return flow_m3h / 3600 * dp_kpa / eff, w * (1 - eff) / CP_WATER, w / CP_WATER


# [start: chamber]
def condensate(h_in, h_out, metal, load, c, t0, t1, volume, loss_kw, minutes):
    """Condensate (kg) and vapour left inside (kg) when an evacuated chamber is heated."""
    s = steam.saturated(t=t1)
    m_v = volume / s.vg
    u_v = s.hg - s.p * s.vg                                  # internal energy of the vapour
    stored = (metal + load) * c * (t1 - t0) + m_v * u_v
    loss = loss_kw * minutes * 60
    return (stored + loss - m_v * h_in) / (h_in - h_out), m_v, u_v
# [end: chamber]


def condensate_in_steps(h_in, metal, load, c, t0, t1, volume, loss_kw, minutes, n=2000,
                        t_out=None):
    """Small steps of temperature; condensate leaves at the metal's temperature, or always at t_out."""
    total, dt = 0.0, (t1 - t0) / n
    for i in range(n):
        t = t0 + (i + .5) * dt
        need = (metal + load) * c * dt + loss_kw * minutes * 60 / n
        total += need / (h_in - steam.liquid(400, t_out or t).h)
    s = steam.saturated(t=t1)
    m_v = volume / s.vg
    return total - m_v * (h_in - (s.hg - s.p * s.vg)) / (h_in - steam.liquid(400, t1).h)


def condensate_by_ode(h_in, metal, load, c, t0, t1, volume, loss_kw, minutes):
    """Another route: both transient balances solved together. The vapour inside is saturated at the
    metal's temperature all the time, so its mass and internal energy grow during the heating."""
    def vapour(t):
        s = steam.saturated(t=t)
        return volume / s.vg, s.hg - s.p * s.vg

    def rate(t, _):
        (ma, ea), (mb, eb) = vapour(t - .05), vapour(t + .05)
        dm, de = (mb - ma) / .1, (mb * eb - ma * ea) / .1
        need = (metal + load) * c + loss_kw * minutes * 60 / (t1 - t0) + de - h_in * dm
        return [need / (h_in - steam.saturated(t=t).hf)]
    return float(solve_ivp(rate, (t0, t1), [0.0], rtol=1e-8, atol=1e-8).y[0, -1])


def main() -> None:
    s = steam.saturated(p=400)
    f = s.p * s.vg
    ev = s.hfg - s.p * (s.vg - s.vf)
    write_output(__file__, "i_terms", [
        *[f"{n:26s} {x:10.3f} kJ/kg" for n, x in per_kg()],
        f"saturated steam 400 kPa: h {s.hg:.1f}, p v {f:.1f}, internal {s.hg - f:.1f} kJ/kg, v {s.vg:.4f}",
        f"boiler water: h {s.hf:.1f}, p v {s.p * s.vf:.3f}",
        f"evaporation {s.hfg:.1f} = molecules {ev:.1f} + push {s.p * (s.vg - s.vf):.1f}"
        f" ({100 * s.p * (s.vg - s.vf) / s.hfg:.1f} %)",
        f"speed for 1 % of evaporation: {math.sqrt(2 * .01 * s.hfg * 1000):.0f} m/s",
        f"speed from an enthalpy drop of 100 kJ/kg: {math.sqrt(2 * 1e5):.0f} m/s"])
    p, a, b = pump(.605, 1500, .55)
    w = 0.75
    write_output(__file__, "j_pumps", [
        f"RO pump 0.605 m3/h, 1.5 MPa, 0.55: {p * 1000:.0f} W; useful {p * .55 * 1000:.0f} W; per kg {1.5 / .55:.3f} kJ",
        f"warming in the pump {a:.3f} K, after the valve {b:.3f} K",
        f"loop: 0.75 kW into 3.0 m3: {w * 3600 / (3000 * CP_WATER):.3f} K/h; 60 h: {60 * w * 3600 / (3000 * CP_WATER):.1f} K",
        f"RO pump, motor 0.80: electricity {p / .80:.3f} kW; loop pump 0.75 kW = {w * 3600:.0f} kJ/h"])
    k = CHAMBER
    h134, h20 = steam.saturated(t=134).hf, steam.liquid(400, 20).h
    hi, mv, uv = condensate(s.hg, h134, **k)
    lo, _, _ = condensate(s.hg, h20, **k)
    mid = condensate_in_steps(s.hg, **k)
    ode = condensate_by_ode(s.hg, **k)
    wet, _, _ = condensate(steam.wet(400, .97).h, h134, **k)
    nist, _, _ = condensate(s.hg, h134, **dict(k, c=.47))
    need = (k["metal"] + k["load"]) * k["c"] * (k["t1"] - k["t0"])
    write_output(__file__, "k_chamber", [
        f"metal and load {need:.0f} kJ; loss {k['loss_kw'] * k['minutes'] * 60:.0f} kJ",
        f"vapour left {mv:.3f} kg, internal energy {uv:.1f} kJ/kg; surplus of filling {mv * (s.hg - uv):.0f} kJ",
        f"h condensate at 134 C {h134:.1f}, at 20 C {h20:.1f} kJ/kg",
        f"condensate: {lo:.2f} (leaves at 20 C) to {hi:.2f} kg (leaves at 134 C); in steps {mid:.2f}",
        f"steam in all: {hi + mv:.2f} kg; mean flow of condensate {hi * 6:.0f} kg/h, of steam {(hi + mv) * 6:.0f} kg/h",
        f"both transient balances, vapour growing: {ode:.2f} kg",
        f"upper limit with 3 % moisture {wet:.2f} kg; with 0.47 kJ/(kg K) for steel {nist:.2f} kg",
        f"quick estimate, latent heat at 134 C only: {need / steam.saturated(t=134).hfg:.2f} kg",
        f"load alone {k['load'] * k['c'] * 114:.0f} kJ = {100 * k['load'] / (k['load'] + k['metal']):.0f} % of the metal and load"])


if __name__ == "__main__":
    main()
