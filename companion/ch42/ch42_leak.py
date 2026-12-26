"""Chapter 42: air leakage of one sterilizer: size of the hole, control chart, trend, day of repair.

    python companion/ch42/ch42_leak.py

The readings are invented (fixed seed) and rounded to 0.001 kPa/min, as in the chapter's table.
Day 1 to 30: after the yearly service, in which the gasket was not changed. Day 31 to 50: the door gasket ages. "Today" is day 50.
"""
from __future__ import annotations

import csv
import math
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import constant, read  # noqa: E402
from ch42_base import save  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
LIMIT = constant("leak_test_limit_10min") / 10          # kPa/min
R = constant("gas_constant")
M_AIR = constant("molar_mass_dry_air") / 1000           # kg/mol
TODAY, LEAD, REACT = 50, 9, 1                           # day; days to get the gasket; days to stop a machine
FRIDAYS = (54, 61, 68, 75)


def readings():
    rng = random.Random(8)
    out = []
    for day in range(1, TODAY + 1):
        true = 0.040 + 0.0022 * max(day - 30, 0)
        out.append((day, round(true + rng.gauss(0, 0.005), 3)))
    return out


def air_flow(rate, volume, t):
    """kg/s of air that raises the pressure by `rate` kPa/min in `volume` m3 at t (C)."""
    return rate * 1000 / 60 * volume * M_AIR / (R * (t + 273.15))


def hole(flow, p_out, t_out, gamma=1.4):
    """Diameter (m) of a sharp ideal hole that passes `flow` kg/s of outside air, choked."""
    r = R / M_AIR
    psi = math.sqrt(gamma / r) * (2 / (gamma + 1)) ** ((gamma + 1) / (2 * (gamma - 1)))
    area = flow * math.sqrt(t_out + 273.15) / (p_out * 1000 * psi)
    return 2 * math.sqrt(area / math.pi), psi


def individuals(values):
    """Mean, standard deviation from the mean moving range, limits (NIST 6.3.2.2)."""
    mean = sum(values) / len(values)
    mr = sum(abs(b - a) for a, b in zip(values, values[1:])) / (len(values) - 1)
    s = mr / 1.128
    return mean, mr, s, mean - 3 * s, mean + 3 * s


def line(points):
    n = len(points)
    tm = sum(t for t, _ in points) / n
    rm = sum(r for _, r in points) / n
    stt = sum((t - tm) ** 2 for t, _ in points)
    str_ = sum((t - tm) * (r - rm) for t, r in points)
    g = str_ / stt
    s = math.sqrt(sum((r - rm - g * (t - tm)) ** 2 for t, r in points) / (n - 2))
    return dict(n=n, tm=tm, rm=rm, stt=stt, str=str_, g=g, s=s, sg=s / math.sqrt(stt))


T18 = 2.101                                             # Student t, 18 degrees of freedom, two-sided 95 %


def predict(f, day):
    centre = f["rm"] + f["g"] * (day - f["tm"])
    half = T18 * f["s"] * math.sqrt(1 + 1 / f["n"] + (day - f["tm"]) ** 2 / f["stt"])
    return centre, half


def first_day(f, level, upper):
    day = TODAY
    while True:
        c, h = predict(f, day)
        if c + (h if upper else 0) >= level:
            return day
        day += 0.01


def futures(f, level, last, trials=200000, seed=0):
    """Chance that some morning reading up to each day is above `level`; mean, slope and scatter are uncertain."""
    rng = np.random.default_rng(seed)
    n, days = f["n"], np.arange(TODAY + 1, last + 1)
    sig = f["s"] * np.sqrt((n - 2) / rng.chisquare(n - 2, trials))
    mean = f["rm"] + sig * rng.standard_normal(trials) / math.sqrt(n)
    slope = f["g"] + sig * rng.standard_normal(trials) / math.sqrt(f["stt"])
    r = mean[:, None] + slope[:, None] * (days - f["tm"]) + sig[:, None] * rng.standard_normal((trials, len(days)))
    return r, {int(d): float(x) for d, x in zip(days, (np.maximum.accumulate(r, 1) > level).mean(0))}


def main():
    data = readings()
    v, tj = read("design", "chamber_volume"), read("design", "exposure_temperature")
    patm, troom = read("design", "atmospheric_pressure"), read("design", "room_temperature")
    m = air_flow(LIMIT, v, tj)
    d, psi = hole(m, patm, troom)
    dil = read("design", "ideal_air_dilution") * patm / read("design", "exposure_pressure")
    leak = LIMIT * 1 / read("design", "exposure_pressure")
    rows = [f"limit {LIMIT:.3f} kPa/min; V {v:.4f} m3; T {tj} C; P_atm {patm} kPa; room {troom} C",
            f"air flow at the limit {m:.4g} kg/s = {m * 6e4:.3f} g/min; psi {psi:.5f}; hole {d * 1000:.3f} mm",
            f"same hole at sea level: {LIMIT * 101.325 / patm:.4f} kPa/min",
            f"a cooling of 1 K at 7 kPa: {7 / (tj + 273.15):.4f} kPa",
            f"air fraction: leak {leak:.3g}, dilution {dil:.3g}, ratio {leak / dil:.2f}", ""]
    base = [r for _, r in data[:30]]
    mean, mr, s, lo, hi = individuals(base)
    rows += [f"baseline mean {mean:.4f} MR {mr:.5f} s {s:.5f} limits {lo:.4f} {hi:.4f}"]
    out = [t for t, r in data if r > hi]
    rows += [f"first above the upper limit: day {out[0]}; false alarms in the first 30: {sum(t <= 30 for t in out)}",
             f"mean run without a change: {1 / math.erfc(3 / math.sqrt(2)):.0f} readings",
             f"five machines every working day: {5 * read('design', 'working_days_per_year') / 370.4:.2f} false alarms a year"]
    f = line(data[30:])
    rows += ["", "day:reading " + " ".join(f"{t}:{r:.3f}" for t, r in data[30:40]),
             "day:reading " + " ".join(f"{t}:{r:.3f}" for t, r in data[40:]),
             f"mean t {f['tm']:.1f} mean r {f['rm']:.5f} Stt {f['stt']:.0f} Str {f['str']:.4f}",
             f"slope {f['g']:.6f} +- {f['sg']:.6f}; s {f['s']:.5f}"]
    cross, early = first_day(f, LIMIT, False), first_day(f, LIMIT, True)
    act = LIMIT - f["g"] * REACT - 3 * s
    rows += [f"centre line reaches the limit on day {cross:.1f}; upper 95 % line on day {early:.1f}",
             f"action level {act:.4f}, reached on day {first_day(f, act, False):.1f}"]
    for day in (TODAY,) + FRIDAYS:
        c, h = predict(f, day)
        rows.append(f"day {day}: {c:.4f} +- {h:.4f}  upper {c + h:.4f}  slope doubled {f['rm'] + f['g'] * (50 - f['tm']) + 2 * f['g'] * (day - 50):.4f}")
    r, p_act = futures(f, act, 66)
    _, p_lim = futures(f, LIMIT, 66)
    rows += ["chance that a reading has passed the action level by day: " + ", ".join(f"{d} {p_act[d]:.2f}" for d in (54, 56, 58, 59, 60)),
             "chance that a test was rejected by day: " + ", ".join(f"{d} {p_lim[d]:.3f}" for d in (61, 66)) + f"; on day 66 alone {(r[:, -1] > LIMIT).mean():.2f}"]
    k = 61 - TODAY
    ran = np.cumsum(r[:, :k] > act, 1) - (r[:, :k] > act) == 0                 # still in service that morning
    rows.append(f"rejected by day 61 although the action level stops the machine: {(ran & (r[:, :k] > LIMIT)).any(1).mean():.4f}")
    for st in (33, 35, 40):
        p = line([x for x in data if x[0] >= st])
        rows.append(f"fit from day {st}: line at the limit on day {p['tm'] + (LIMIT - p['rm']) / p['g']:.1f}")
    side, run = None, 0
    for t, x in data:
        run = run + 1 if (x > mean) == side else 1
        side = x > mean
        if run == 8:
            rows.append(f"eight in a row on one side first on day {t}; without a change once in {2 ** 8 - 1} readings")
            break
    rows.append(f"below the action level today, rejected tomorrow: {0.5 * math.erfc(3 / 2):.4f}; pass chance 0.2 at a true rate {LIMIT + 0.8416 * s:.4f}")
    rows.append(f"gasket arrives on day {TODAY + LEAD}")
    save(__file__, "leak", rows)
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "ch42-leak.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["day", "rate"]); w.writerows(data)
    with open(os.path.join(DATA, "ch42-trend.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["day", "centre", "low", "high"])
        for day in range(31, 77):
            c, h = predict(f, day)
            w.writerow([day, f"{c:.5f}", f"{c - h:.5f}", f"{c + h:.5f}"])


if __name__ == "__main__":
    main()
