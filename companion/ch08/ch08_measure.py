"""Chapter 8, lessons on measurement: platinum thermometer, signal, lag, uncertainty,
differential pressure, conductivity.

    python companion/ch08/ch08_measure.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, write_output  # noqa: E402
from steam import liquid, p_sat, t_sat  # noqa: E402

A, B, G = constant("pt100_coefficient_a"), constant("pt100_coefficient_b"), constant("standard_gravity")


# [start: pt100]
def resistance(t, r0=100.0):
    """Resistance (ohm) of a platinum thermometer at t (C), 0 C and above."""
    return r0 * (1 + A * t + B * t * t)


def temperature(r, r0=100.0):
    """The inverse: the root of the quadratic that is near the straight line."""
    return (-A + math.sqrt(A * A - 4 * B * (1 - r / r0))) / (2 * B)
# [end: pt100]


def slope(t, r0=100.0):
    return r0 * (A + 2 * B * t)


def tolerance(t, cls):
    """Tolerance half-width (C) of a new sensor, IEC 60751 classes as quoted in ti_rtd."""
    a, b = {"A": (0.15, 0.002), "B": (0.30, 0.005)}[cls]
    return a + b * abs(t)


def scale(i, low, high):
    """Value for a current i (mA) on a 4-20 mA signal."""
    return low + (i - 4) / 16 * (high - low)


def current(x, low, high):
    return 4 + 16 * (x - low) / (high - low)


def two_point(reading, r1, t1, r2, t2):
    """Correct a reading with two calibration points (reading r, reference t)."""
    return t1 + (reading - r1) * (t2 - t1) / (r2 - r1)


def step_reading(t, start, end, tau):
    return end + (start - end) * math.exp(-t / tau)


def lag_on_ramp(t, rate, tau):
    """True minus read value, t seconds after a ramp of `rate` begins."""
    return rate * tau * (1 - math.exp(-t / tau))


def attenuation(period, tau):
    return 1 / math.sqrt(1 + (2 * math.pi * tau / period) ** 2)


def sensor_tau(mass, cp, h, area):
    return mass * cp / (h * area)


# [start: budget]
def combined(parts):
    """Combined standard uncertainty of independent parts (name, half-width, kind)."""
    div = {"rect": math.sqrt(3), "2s": 2.0, "s": 1.0}
    each = [(name, a / div[kind]) for name, a, kind in parts]
    return each, math.sqrt(sum(u * u for _, u in each))
# [end: budget]


SPAN = 200.0
COUNT = SPAN / (4096 * 16 / 20)      # 12-bit card, 0-20 mA
COMMON = [("transmitter 0.1 % of span", 0.001 * SPAN, "rect"),
          ("half a count of the 12-bit card", COUNT / 2, "rect"),
          ("place of the sensor", 0.30, "rect"), ("scatter of repeated readings", 0.05, "s")]
CALIBRATED = [("calibration certificate, 2 u", 0.10, "2s"), ("drift since calibration", 0.15, "rect")] + COMMON
NEW_B = [("class B tolerance at 134 C", tolerance(134, "B"), "rect"), ("two wires, 0.35 to 0.65 ohm each",
         2 * 0.15 / slope(134), "rect")] + COMMON


def level(dp, rho):
    """Water height (m) from a pressure difference (kPa)."""
    return dp * 1000 / (rho * G)


def orifice(dp, d, big, cd=0.61, rho=998.0):
    """Flow (m3/h) through an orifice of diameter d in a pipe (m), dp in kPa."""
    a = math.pi * d * d / 4
    return 3600 * cd * a * math.sqrt(2 * dp * 1000 / (rho * (1 - (d / big) ** 4)))


def at_25(kappa, t, alpha):
    return kappa / (1 + alpha * (t - 25))


def main() -> None:
    p134 = p_sat(134)
    r2, s = resistance(134), slope(134)
    write_output(__file__, "a_reading", [
        "two-point correction: reading 0.4 at 0.0, 122.2 at 121.1",
        f"  slope {(121.1 - 0) / (122.2 - .4):.5f}; reading 134.0 -> {two_point(134, .4, 0, 122.2, 121.1):.2f} C",
        f"  correction at 134: {two_point(134, .4, 0, 122.2, 121.1) - 134:.2f} C",
        *[f"class {c}: at 0 C {tolerance(0, c):.2f}, at 100 C {tolerance(100, c):.2f},"
          f" at 134 C {tolerance(134, c):.3f} C" for c in "AB"],
        "readings 133.92 134.03 133.98 134.06 133.96: mean and standard deviation",
        "  {:.3f} {:.3f}".format(*stats([133.92, 134.03, 133.98, 134.06, 133.96])),
    ])
    write_output(__file__, "b_signal", [
        f"R(0) = {resistance(0):.3f}, R(134) = {r2:.3f} ohm, slope at 134 = {s:.4f} ohm/C",
        f"back: T({r2:.3f}) = {temperature(r2):.3f} C",
        f"two wires of 0.5 ohm each: T = {temperature(r2 + 1):.2f} C, linear estimate +{1 / s:.2f} C",
        f"slope at 0 C {slope(0):.4f}, at 121.1 C {slope(121.1):.4f}; 1 ohm gives {1 / slope(0):.2f} and"
        f" {1 / slope(121.1):.2f} C",
        f"class B at 121.1 C {tolerance(121.1, 'B'):.2f} C; 0.4 C at 0 C is {.4 * slope(0):.2f} ohm",
        f"134 C on a 12-bit card: {14.72 / 20 * 4096:.0f}",
        f"wires 0.35 to 0.65 ohm each, 0.5 assumed: +-{2 * .15 / s:.2f} C",
        f"134 C on 0-200 C: {current(134, 0, 200):.3f} mA; {scale(14.72, 0, 200):.2f} C",
        f"current error 0.02 mA: {0.02 / 16 * 200:.3f} C on 0-200, {0.02 / 16 * 100:.3f} C on 50-150",
        f"3.6 mA would read {scale(3.6, 0, 200):.1f} C; 21 mA would read {scale(21, 0, 200):.1f} C",
        f"12 bit, 0-20 mA: {20 / 4096 * 1000:.3f} microampere, {COUNT:.4f} C per count",
        f"8 bit: {200 / (256 * .8):.3f} C per count",
        *[f"mean of {n:3d}: noise 0.20 -> {0.2 / math.sqrt(n):.3f} C" for n in (4, 16, 100)],
    ])
    # sensor: steel sleeve, 3 mm radius, 30 mm long
    m = round(7900 * math.pi * .006 ** 2 / 4 * .03, 4)       # solid steel, 7900 kg/m3
    area = 2 * math.pi * .003 * .03
    write_output(__file__, "c_response", [
        f"sleeve: mass {m * 1000:.1f} g, area {area * 1e4:.2f} cm2, cp 500 J/(kg K)",
        *[f"  h = {h:6.0f} W/(m2 K): tau = {sensor_tau(m, 500, h, area):7.1f} s" for h in (300, 5000, 10)],
        *[f"after {n} tau: {100 * (1 - math.exp(-n)):.1f} %" for n in (1, 2, 3, 4, 5)],
        f"step 25 -> 134 C, tau 20 s: within 0.5 C after {20 * math.log(109 / .5):.0f} s",
        f"ramp 6 C/min = 0.1 C/s, tau 20 s: lag {lag_on_ramp(1e6, .1, 20):.2f} C;"
        f" after 60 s {lag_on_ramp(60, .1, 20):.2f} C",
        *[f"wave of period {p} s, tau 20 s: reading has {attenuation(p, 20):.3f} of the amplitude"
          for p in (30, 60, 130, 600)],
    ])
    rows = []
    for name, parts in (("calibrated class A, four wires", CALIBRATED), ("class B from the box, two wires", NEW_B)):
        each, u = combined(parts)
        rows += [name] + [f"  {n:36s} {v:.4f}   {100 * v * v / u / u:4.1f} % of u2" for n, v in each]
        rows += [f"  combined {u:.3f}; 2 u = {2 * u:.2f} C"]
    rows += ["place halved: 2 u = {:.2f}".format(2 * combined(CALIBRATED[:4] + [("place", .15, "rect")]
                                                             + CALIBRATED[5:])[1]),
             "drift halved: 2 u = {:.2f}".format(2 * combined([CALIBRATED[0], ("drift", .075, "rect")]
                                                             + CALIBRATED[2:])[1])]
    write_output(__file__, "k_budget", rows)
    rh, rc = 1 / liquid(p134, 134).v, 1 / liquid(101.325, 20).v
    dp = rc * G * .4 / 1000
    ref = orifice(25, .02, .05)
    write_output(__file__, "d_pressure", [
        f"P_sat(133.5) = {p_sat(133.5):.2f}, P_sat(134.5) = {p_sat(134.5):.2f} kPa",
        f"P_sat(134) = {p134:.2f} kPa; dP/dT = {(p_sat(134.5) - p_sat(133.5)):.2f} kPa/C",
        f"0-600 kPa, 0.25 % = 1.5 kPa -> {1.5 / (p_sat(134.5) - p_sat(133.5)):.3f} C",
        f"saturation temperature at 300 and 310 kPa: {t_sat(300):.2f} {t_sat(310):.2f}",
        f"gauge reading {p134 - 101.325:.1f} kPa at 101.3; same gauge at 90 kPa atmosphere:"
        f" {t_sat(p134 - 101.325 + 90):.2f} C",
        f"water: {rc:.1f} kg/m3 at 20 C, {rh:.1f} at 134 C",
        f"0.40 m at 20 C gives {dp:.3f} kPa; same at 134 C means {level(dp, rh):.3f} m",
        f"orifice 20 mm in 50 mm, 25 kPa: {ref:.3f} m3/h",
        *[f"  dp {d:6.2f} kPa: flow {orifice(d, .02, .05):.3f}; error 0.10 kPa -> {100 * (math.sqrt(1 + .1 / d) - 1):.1f} %"
          f" (linear {5 / d:.1f} %)" for d in (25, 6.25, 1, .25)],
    ])
    k = at_25(6.6, 35, .02)
    write_output(__file__, "e_conductivity", [
        f"cell 0.10 1/cm, conductance 66 microS -> {0.10 * 66:.2f} microS/cm",
        f"resistance of 6.6 microS/cm in cell 0.1: {1e6 / 66:.0f} ohm; cell 1.0: {1e6 / 6.6:.0f} ohm",
        f"6.6 microS/cm at 35 C, 2 %/C -> {k:.2f} at 25 C",
        *[f"  coefficient {100 * a:.1f} %/C -> {at_25(6.6, 35, a):.2f}" for a in (.022, .03, .023, .074)],
    ])
    with open(os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data", "ch08-lag.csv"), "w",
              encoding="utf-8", newline="\n") as fh:
        fh.write("t,true,read\n")
        x, prev = 100.0, 100.0
        for i in range(0, 1201):
            t = i * .5
            true = min(134, 100 + .1 * t) if t < 440 else 134 - .1 * (t - 440)
            x += (true - x) * .5 / 20
            if i % 8 == 0:
                fh.write(f"{t},{true:.3f},{x:.3f}\n")


def stats(v):
    m = sum(v) / len(v)
    return m, math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


if __name__ == "__main__":
    main()
