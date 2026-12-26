"""Chapter 44: energy and water of the year, energy line, life-cycle cost, proposals, economic life.

    python companion/ch44/ch44_cost.py
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import publish, read, write_output  # noqa: E402
from steam import saturated  # noqa: E402


def d(key):
    return read("design", key)


DAYS, YEARS = d("working_days_per_year"), d("sterilizer_design_life")
PE, PW, PS = d("electricity_price"), d("water_price"), d("salt_price")
INVEST, MFRAC, RATE = d("investment_cost"), d("maintenance_cost_fraction"), d("discount_rate")


# ---- the owner's numbers, reproduced from the values of the other chapters
def quantities():
    ratio = d("units_per_day_design_year") / d("units_design_day")
    water = (d("first_pass_pump_power") * d("first_pass_run_hours_design_day")
             + d("second_pass_pump_power") * sum(d("second_pass_run_profile")) + d("rinse_loop_pump_power") * 24)
    vac = d("cycles_design_day") * d("electric_energy_per_cycle")
    day = d("steam_electric_energy_design_day") + water + vac
    return dict(ratio=ratio, water_plant=water, vacuum=vac, day=day, year=day * ratio * DAYS,
                raw=d("raw_water_design_day") * ratio * DAYS, salt=d("softener_salt_design_day") * ratio * DAYS)


# [start: lcc]
def factor(i, n):
    """Present worth of 1 USD at the end of each of n years."""
    return n if i == 0 else (1 - (1 + i) ** -n) / i


def life_cycle(invest=INVEST, pe=PE, pw=PW, ps=PS, mfrac=MFRAC, i=RATE, n=YEARS):
    q = quantities()
    yearly = q["year"] * pe + q["raw"] * pw + q["salt"] * ps + mfrac * invest
    return invest + factor(i, n) * yearly, yearly
# [end: lcc]


def line_of_day():
    """Fixed and variable part of the electric energy of a day (kWh, kWh per unit)."""
    q = quantities()
    kept = d("condensate_return_fraction") * d("steam_design_day")          # jackets and pipes, kg/d
    fixed_steam = kept * d("generator_heat_per_kg") / 3600 / d("generator_electric_efficiency")
    varying = (d("makeup_water_design_day") + d("rinse_water_design_day") * 1000) * (1 + d("permeate_loss_fraction"))
    first = d("first_pass_pump_power") * d("first_pass_run_hours_design_day")
    first_varying = first * varying / 1000 / d("permeate_design_day")
    fixed = (fixed_steam + d("second_pass_pump_power") * sum(d("second_pass_run_profile"))
             + d("rinse_loop_pump_power") * 24 + first - first_varying)
    return fixed, (q["day"] - fixed) / d("units_design_day"), fixed_steam


# teaching record: units per day of 18 months; from month 13 a trap passes live steam
UNITS = [214, 221, 226, 219, 205, 172, 224, 228, 231, 226, 233, 221, 229, 176, 230, 226, 235, 224]
LEAK = 35.0                  # kWh a day
NOISE = 6.0                  # kWh a day, scatter of the meter readings and of the load mix


def record():
    a, b, _ = line_of_day()
    rng = random.Random(7)
    return [a + b * n + rng.gauss(0, NOISE) + (LEAK if k >= 12 else 0) for k, n in enumerate(UNITS)]


# [start: fit]
def fit(x, y):
    """Least squares y = a + b x; also the standard deviation of the residuals."""
    mx, my = sum(x) / len(x), sum(y) / len(y)
    b = sum((p - mx) * (q - my) for p, q in zip(x, y)) / sum((p - mx) ** 2 for p in x)
    a = my - b * mx
    s = math.sqrt(sum((q - a - b * p) ** 2 for p, q in zip(x, y)) / (len(x) - 2))
    return a, b, s
# [end: fit]


def proposals():
    """USD a year; teaching estimates, each from its own balance."""
    q = quantities()
    cyc = d("cycles_design_year_mean")
    per_kg = d("steam_electric_energy_per_kg")
    unit_heat = d("load_steel_per_unit") * d("steel_heat_capacity") + d("load_textile_per_unit") * d("textile_heat_capacity")
    # total warming of the load: approach rule of chapter 19, re-cooling between pulses included
    after, ts = d("load_temperature_after_admissions"), saturated(p=d("pulse_high_pressure")).t
    f = d("pulse_approach_fraction")
    start = [d("room_temperature")] + [(after[k] - f * ts) / (1 - f) for k in (1, 2)]
    rises = [after[k] - start[k] for k in range(3)]
    drop = (after[1] - start[2])                                  # the last re-cooling is taken like the one before it
    rises.append(after[3] - (after[2] - drop))
    unit_steam = unit_heat * sum(rises) / (d("supply_enthalpy") - saturated(p=d("pulse_high_pressure")).hf)
    # the jacket stays hot between the cycles, so only the steam of the chamber is saved
    fixed_steam = d("steam_per_cycle_chamber") - d("chamber_units") * unit_steam
    fill2 = 0.95
    fewer = cyc - d("units_per_day_design_year") / (d("chamber_units") * fill2)
    kwh_full = fewer * DAYS * (fixed_steam * per_kg + d("electric_energy_per_cycle"))
    salt_per_m3 = d("softener_salt_design_day") / d("softened_water_design_day")
    m3_full = fewer * DAYS * d("soft_water_per_cycle") / 1000
    seal = cyc * DAYS * d("vacuum_pump_water_per_cycle") / 1000 * 0.8
    conc = d("first_pass_concentrate_design_day") * q["ratio"] * DAYS
    exposure_kwh = cyc * DAYS * (d("steam_exposure_mass") / d("exposure_time") * per_kg + 0.5 / 60)
    hot = d("steam_design_day") / d("steam_mean_hot_hours")
    idle_kwh = d("jacket_steam_flow") * hot * d("generator_heat_per_kg") / 3600 / d("generator_electric_efficiency") * DAYS
    return dict(unit_steam=unit_steam, warming=sum(rises), fixed_steam=fixed_steam, fewer=fewer, kwh_full=kwh_full, m3_full=m3_full,
                salt_per_m3=salt_per_m3, seal=seal, conc=conc, exposure_kwh=exposure_kwh, idle_kwh=idle_kwh, hot=hot,
                usd=dict(exposure=exposure_kwh * PE, idle=idle_kwh * PE,
                         full=kwh_full * PE + m3_full * (PW + salt_per_m3 * PS),
                         concentrate=conc * PW, seal=seal * (PW + salt_per_m3 * PS)))


# [start: age]
def yearly_equivalent(price, first, growth, n, i=0.0):
    """Equal yearly cost of a machine kept n years; upkeep first, first + growth, ..."""
    pv = price + sum((first + growth * (k - 1)) * (1 + i) ** -k for k in range(1, n + 1))
    return pv / factor(i, n)
# [end: age]


PRICE, FIRST, GROWTH = 120000.0, 6000.0, 1000.0              # USD, USD/a, USD/a per year (teaching values)


def report():
    q = quantities()
    out = ["Quantities of the design year"] + [f"  {k:12s} {v:12.4f}" for k, v in q.items()]
    lcc, yearly = life_cycle()
    w = factor(RATE, YEARS)
    parts = dict(electricity=q["year"] * PE, water=q["raw"] * PW, salt=q["salt"] * PS, maintenance=MFRAC * INVEST)
    out += [f"Factor {w:.4f} a; yearly {yearly:.0f} USD; life-cycle cost {lcc:.0f} USD"]
    out += [f"  {k:12s} {v:9.0f} USD/a  {100 * v / yearly:5.1f} % of yearly  present worth {w * v:9.0f}  "
            f"{100 * w * v / lcc:5.1f} %" for k, v in parts.items()]
    units = d("units_per_day_design_year") * DAYS
    out += [f"  investment share {100 * INVEST / lcc:.1f} %; equal yearly cost {lcc / w:.0f} USD/a; units {units:.0f}/a; "
            f"{lcc / w / units:.2f} USD/unit",
            f"  steam electricity per unit {d('steam_electric_energy_design_day') / d('units_design_day') * PE:.4f} USD",
            f"  specific: {q['year'] / units:.3f} kWh/unit, {1000 * q['raw'] / units:.0f} L/unit"]
    lk, yk = life_cycle()[0], 0
    qk = (d("raw_water_per_year_kabul"), d("salt_per_year_kabul"))
    ek = (d("electric_energy_design_day") + d("water_plant_energy_design_day_kabul") - d("water_plant_energy_design_day")) * q["ratio"] * DAYS
    yk = ek * PE + qk[0] * PW + qk[1] * PS + MFRAC * INVEST
    out.append(f"  Kabul: yearly {yk:.0f}, life {INVEST + w * yk:.0f}, more {w * yk + INVEST - lk:.0f}")
    out.append("Changes of the life-cycle cost, thousand USD")
    for name, lo, hi in tornado():
        out.append(f"  {name:12s} {lo:8.1f} {hi:8.1f}")
    a, b, fs = line_of_day()
    out += [f"Energy of a day: fixed {a:.1f} (steam {fs:.1f}) kWh, {b:.4f} kWh/unit",
            f"  mean day of the design year {a + b * d('units_per_day_design_year'):.1f} kWh; design rule "
            f"{q['day'] * q['ratio']:.1f}; year {DAYS * (a + b * d('units_per_day_design_year')):.0f} kWh, "
            f"more by {DAYS * (a + b * d('units_per_day_design_year') - q['day'] * q['ratio']) * PE:.0f} USD/a",
            f"  at opening {a + b * d('units_per_day'):.1f} kWh/d, fixed share {100 * a / (a + b * d('units_per_day')):.0f} %"]
    first = read("revised_water", "first_pass_pump_power") * read("revised_water", "first_pass_run_hours_design_day")
    second = d("second_pass_pump_power") * read("revised_water", "second_pass_run_hours")
    pumps, vac = first + second + 24 * d("rinse_loop_pump_power"), d("cycles_design_day") * read("revised_steam", "electric_energy_per_cycle")
    steam = read("revised_steam", "steam_electric_energy_design_day")
    out += [f"Revised design day: pumps {first:.2f} + {second:.2f} + {24 * d('rinse_loop_pump_power'):.2f} = {pumps:.1f} kWh",
            f"  steam {steam:.1f} + pumps {pumps:.1f} + cycles {vac:.1f} = {steam + pumps + vac:.0f} kWh; first design {q['day']:.1f}"]
    y = record()
    fa, fb, s = fit(UNITS[:12], y[:12])
    out.append(f"Record: fit of 12 months {fa:.1f} + {fb:.4f} n, s = {s:.1f} kWh")
    keep = [k for k in range(12) if k != 5]                      # month 6 judged by a line that has not seen it
    ga, gb, gs = fit([UNITS[k] for k in keep], [y[k] for k in keep])
    mean = sum(UNITS[k] for k in keep) / 11
    spread = gs * math.sqrt(1 + 1 / 11 + (UNITS[5] - mean) ** 2 / sum((UNITS[k] - mean) ** 2 for k in keep))
    out.append(f"  month 6 left out: line {ga:.1f} + {gb:.3f} n, month 6 off by {y[5] - ga - gb * UNITS[5]:.1f}, "
               f"standard deviation of such a prediction {spread:.1f}")
    out.append("  design line: " + ", ".join(f"month {k}: {(a + b * UNITS[k - 1]) / UNITS[k - 1]:.3f} kWh/unit" for k in (5, 6)))
    total = 0.0
    for k, (n, e) in enumerate(zip(UNITS, y), 1):
        r = e - fa - fb * n
        if k > 12:
            total += r
        out.append(f"  month {k:2d}: {n} units/d {e:6.1f} kWh/d  {e / n:.3f} kWh/unit  residual {r:6.1f}" + (f"  sum {total:6.1f}" if k > 12 else ""))
    p = proposals()
    out.append("Proposals")
    out += [f"  {k:12s} {v:10.4f}" for k, v in p.items() if k != "usd"]
    out += [f"  {k:12s} {v:8.1f} USD/a = {100 * v / yearly:.3f} % of the yearly cost" for k, v in p["usd"].items()]
    late = sum(GROWTH * (k - 1) * (1 + RATE) ** -k for k in range(1, YEARS + 1))
    out.append(f"Growing upkeep, present value: {late:.0f} USD for one machine, {5 * late:.0f} for five")
    out.append("Economic life")
    out.append(f"  sqrt(2 I / g) = {math.sqrt(2 * PRICE / GROWTH):.2f} years")
    for n in (5, 10, 14, 15, 16, 20, 25, 30):
        out.append(f"  {n:2d} years: {yearly_equivalent(PRICE, FIRST, GROWTH, n):8.0f} USD/a; discounted {yearly_equivalent(PRICE, FIRST, GROWTH, n, RATE):8.0f}")
    best = min(range(1, 60), key=lambda n: yearly_equivalent(PRICE, FIRST, GROWTH, n, RATE))
    out.append(f"  best discounted {best} years")
    return out


def tornado():
    base = life_cycle()[0]
    f = lambda **k: (life_cycle(**k)[0] - base) / 1000                                     # noqa: E731
    return [("investment", f(invest=INVEST * .7), f(invest=INVEST * 1.3)),
            ("rate", f(i=0.12), f(i=0.04)),
            ("maintenance", f(mfrac=MFRAC * .7), f(mfrac=MFRAC * 1.3)),
            ("electricity", f(pe=PE * .7), f(pe=PE * 1.3)),
            ("water", f(pw=PW * .7), f(pw=PW * 1.3)),
            ("salt", f(ps=PS * .7), f(ps=PS * 1.3))]


def main():
    write_output(__file__, "cost", [w for s in report() for w in textwrap.wrap(s, 78, subsequent_indent="    ")])
    folder = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    y = record()
    with open(os.path.join(folder, "ch44-energy.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("k,n,e,spec\n")
        fh.writelines(f"{k},{n},{e:.2f},{e / n:.4f}\n" for k, (n, e) in enumerate(zip(UNITS, y), 1))
    with open(os.path.join(folder, "ch44-age.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("n,price,upkeep,sum\n")
        for n in range(4, 36):
            up = FIRST + GROWTH * (n - 1) / 2
            fh.write(f"{n},{PRICE / n / 1000:.4f},{up / 1000:.4f},{(PRICE / n + up) / 1000:.4f}\n")
    a, b, _ = line_of_day()
    rec = lambda v, u, n: dict(value=round(v, 4), unit=u, note=n, tag="computed",               # noqa: E731
                               source="companion/ch44/ch44_cost.py", retrieved="2026-12-25")
    publish("ch44", {
        "fixed_electric_energy_per_day": rec(a, "kWh/d", "electric energy of a day that does not depend on the units"),
        "variable_electric_energy_per_unit": rec(b, "kWh/unit", "electric energy that one more unit adds"),
        "equal_yearly_cost": rec(life_cycle()[0] / factor(RATE, YEARS), "USD/a", "life-cycle cost as an equal yearly amount"),
        "saving_shorter_exposure": rec(proposals()["usd"]["exposure"], "USD/a", "upper limit of the saving of 1 min less exposure"),
    })


if __name__ == "__main__":
    main()
