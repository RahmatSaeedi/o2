"""Appendix C: one small calculation, done three times, and what each kind of test can catch.

    python companion/appC/appC_sheet.py

The calculation: blowdown B of the steam generators (chapter 23) from the salt balance
    (S + B) c_f = B c_b
S steam, kg/d; c_f, c_b dissolved solids of the feed and of the generator water, mg/L (1 kg = 1 L).
Its spreadsheet form is blowdown_sheet.csv. Faults are planted on purpose; five tests look for them.
"""
from __future__ import annotations

import csv
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402


def d(key):
    return read("design", key)


# [start: blowdown]
def blowdown(steam, feed_salt, limit):
    """Blowdown (kg/d) that keeps the generator water at `limit`."""
    if not 0 <= feed_salt < limit:
        raise ValueError("needs 0 <= feed_salt < limit (mg/L)")
    return steam * feed_salt / (limit - feed_salt)
# [end: blowdown]


def salt_in(steam, b, feed_salt):
    return (steam + b) * feed_salt


def follow(steam, b, feed_salt, water, days, enters=salt_in, dt=0.01):
    """Second road: follow the salt of the generator water in time; returns mg/L at the end."""
    c = feed_salt
    for _ in range(round(days / dt)):
        c += dt * (enters(steam, b, feed_salt) - b * c) / water
    return c


INPUT = dict(steam=d("steam_design_day"), feed_salt=d("feed_water_tds"), limit=d("generator_water_tds_limit"))
WATER = d("generators_duty") * d("generator_water_content")

# name: (formula used, inputs used, salt that enters in the second road)
FAULTS = {
    "no fault": (blowdown, {}, salt_in),
    "plus instead of minus": (lambda s, f, m: s * f / (m + f), {}, salt_in),
    "blowdown feed forgotten, once": (lambda s, f, m: s * f / m, {}, salt_in),
    "blowdown feed forgotten, both": (lambda s, f, m: s * f / m, {}, lambda s, b, f: s * f),
    "steam in kg/h": (blowdown, {"steam": d("steam_mean_hot_hours")}, salt_in),
    "salt of the permeate taken": (blowdown, {"feed_salt": d("first_pass_permeate_tds")}, salt_in),
    "droplets not in the model": (blowdown, {}, salt_in),
}


def near(a, b, part=1e-3):
    return abs(a - b) <= part * abs(b)


def tests(formula, change, enters):
    """The five tests; True = the test passes, so it saw nothing."""
    x = dict(INPUT, **change)
    b = formula(x["steam"], x["feed_salt"], x["limit"])
    return dict(
        pencil=near(formula(1000.0, 20.0, 520.0), 40.0),                      # 1000 x 20/500
        limits=abs(formula(1000.0, 0.0, 500.0)) < 1e-9 and near(formula(1000.0, 250.0, 500.0), 1000.0),
        balance=near(salt_in(x["steam"], b, x["feed_salt"]), b * x["limit"]),
        second=near(follow(x["steam"], b, x["feed_salt"], WATER, 40 * WATER / b, enters, WATER / b / 100), x["limit"]),
        project=near(b, d("blowdown_design_day")),
    )


# ---- the spreadsheet form ---------------------------------------------------------------------------
def sheet():
    """Values of column C of blowdown_sheet.csv, computed as a spreadsheet does."""
    with open(os.path.join(HERE, "blowdown_sheet.csv"), encoding="utf-8", newline="") as fh:
        rows = list(csv.reader(fh))
    cell = {}
    names = dict(IF=lambda c, a, b: a if c else b, ABS=abs, AND=lambda *a: all(a))
    for n, row in enumerate(rows, 1):
        text = row[2]
        if text.startswith("="):
            cell[f"C{n}"] = eval(re.sub(r"C(\d+)", r"cell['C\1']", text[1:]), {"__builtins__": {}}, dict(names, cell=cell))  # our own file
        elif n > 1:
            cell[f"C{n}"] = float(text)
    return cell


def chance_of_error(cells, share=0.039):
    """Chance of at least one wrong cell among `cells` independent ones."""
    return 1 - (1 - share) ** cells


def with_droplets(dryness=0.99):
    """Generator water (mg/L) if wet steam carries droplets of it: (S+B) c_f = [B + (1-chi) S] c."""
    s, f, b = INPUT["steam"], INPUT["feed_salt"], blowdown(**INPUT)
    return salt_in(s, b, f) / (b + (1 - dryness) * s)


def with_droplets_returned(dryness=0.99):
    """The same, when condensate returns and brings its share of the droplet salt back to the feed."""
    s, f, b = INPUT["steam"], INPUT["feed_salt"], blowdown(**INPUT)
    return salt_in(s, b, f) / (b + (1 - d("condensate_return_fraction")) * (1 - dryness) * s)


def winter():
    """Generator water (mg/L) with the summer blowdown and the permeate of the winter; dry steam."""
    s, b = INPUT["steam"], blowdown(**INPUT)
    return (s * (1 - d("condensate_return_fraction")) + b) * d("first_pass_permeate_tds_winter") / b


def main():
    b, c = blowdown(**INPUT), sheet()
    out = [f"S {INPUT['steam']:.1f} kg/d, c_f {INPUT['feed_salt']:.2f}, c_b {INPUT['limit']:.0f} mg/L",
           f"x = {b / INPUT['steam']:.5f}   B = {b:.2f} kg/d   sheet {c['C6']:.2f}   design {d('blowdown_design_day'):.2f}",
           f"salt in {c['C7']:.0f} mg/d, out {c['C8']:.0f} mg/d, checks {c['C9']} {c['C10']}",
           f"second road: tau = {WATER / b:.2f} d; after 1, 3, 40 tau: "
           + ", ".join(f"{follow(INPUT['steam'], b, INPUT['feed_salt'], WATER, n * WATER / b):.1f}" for n in (1, 3, 40)),
           f"with 1 percent droplets: {with_droplets():.0f} mg/L instead of {INPUT['limit']:.0f}",
           f"  if the condensate brings its droplet salt back: {with_droplets_returned():.0f} mg/L",
           f"salt in the steam then: {0.01 * with_droplets():.1f} mg/kg",
           f"limit 300 mg/L instead: B {blowdown(INPUT['steam'], INPUT['feed_salt'], 300):.1f} kg/d, "
           f"{blowdown(INPUT['steam'], INPUT['feed_salt'], 300) / b:.2f} times",
           f"winter permeate {d('first_pass_permeate_tds_winter'):.1f} mg/L, same blowdown, no droplets: {winter():.0f} mg/L",
           f"steam in kg/h by mistake: B/S = {blowdown(d('steam_mean_hot_hours'), INPUT['feed_salt'], INPUT['limit']) / INPUT['steam']:.4f}"]
    write_output(__file__, "e_sheet", out)
    out = [f"{'planted fault':30s}{'B kg/d':>8s}  pencil limits balance second project"]
    for name, (formula, change, enters) in FAULTS.items():
        x = dict(INPUT, **change)
        seen = tests(formula, change, enters)
        out.append(f"{name:30s}{formula(*x.values()):8.2f}  " + " ".join(f"{'-' if ok else 'SEEN':>{w}s}" for ok, w in zip(seen.values(), (6, 6, 7, 6, 7))))
    write_output(__file__, "f_faults", out)
    out = ["cells  chance of at least one wrong cell (3.9 percent each, independent)"]
    out += [f"{n:5d}  {chance_of_error(n):.2f}" for n in (3, 6, 20, 60, 100)]
    write_output(__file__, "g_cells", out)


if __name__ == "__main__":
    main()
