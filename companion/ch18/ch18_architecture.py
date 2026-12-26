"""Chapter 18: relations for comparing arrangements of a system and for checking interfaces.

Times in h, pressure in kPa absolute, flow in kg/h or m3/h, money in USD (invented prices).
Every relation is derived in the chapter; the project numbers are read from companion/design.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import read  # noqa: E402

YEAR = 8760.0


def d(key):
    return read("design", key)


# ---- teaching assumptions of this chapter (ledger, section "data") -----------------------
FUEL_PRICE = 0.08            # USD per kWh of fuel heat (lower heating value)
CENTRAL_LINE = 300.0         # m, boiler house to sterile service
PRICE = {"train": 45000.0, "line": 30000.0, "tank": 9000.0}      # USD installed
BIG_RESERVE = 8.0            # h, reserve of the larger tank
WEIGHTS = {"cost": 0.25, "hours": 0.35, "age": 0.15, "service": 0.15, "growth": 0.10}
SOFT_VALUE = 0.5             # one hour of soft water / one hour of dialysis water
SOFT_TANK_HOURS = 8.0        # h, cover of a soft-water tank at the mean use of the working day
BAD_PERMEATE, TANK_LIMIT = 200.0, 50.0        # mg/L, a damaged element; limit at the tank


# ---- time without service ----------------------------------------------------------------
def off(up, rep):
    """Long-run fraction of time that one unit is down."""
    return rep / (up + rep)


# [start: group]
def group_off(need, n, u, share, rep, reserve=0.0):
    """Fraction of time with fewer than `need` of `n` equal units, beyond a buffer of `reserve` hours
    (a list: one cover time for each hour of the day). `share` of the failures stops all units together."""
    if n == 1:
        share = 0.0                               # nothing to be common with
    cover = reserve if isinstance(reserve, list) else [reserve]

    def left(t_repair):
        return sum(math.exp(-t / t_repair) for t in cover) / len(cover)
    own, common = u * (1 - share), u * share
    total = common * left(rep)
    for j in range(n - need + 1, n + 1):          # j units down; n - need + 1 is by far the most frequent
        ways = math.comb(n, j) * own ** j * (1 - own) ** (n - j)
        total += (1 - common) * ways * left(rep / (n - need + 1))
    return total
# [end: group]


UNITS = {"pre": ("pretreatment", 1, 1), "first": ("first_pass", 1, 2),
         "second": ("second_pass", 1, 2), "power": ("power", 1, 1)}


def dialysis_hours(train=0, line=0, reserve=0.0, pre_up=None, share=None):
    """Hours a year without dialysis water, part by part. The tank helps only what stands before it."""
    share = d("common_cause_fraction") if share is None else share
    out = {}
    for key, (name, need, n) in UNITS.items():
        up, rep = d(name + "_mtbf"), d(name + "_mttr")
        if key == "pre":
            n += line
            up = pre_up or up
        if key == "first":
            n += train
        out[key] = YEAR * group_off(need, n, off(up, rep), share, rep, reserve if key in ("pre", "first") else 0.0)
    out["sum"] = sum(out.values())
    return out


# ---- steam source ------------------------------------------------------------------------
def line_loss_ratio(length):
    """Heat lost by a hot line in a day / heat of the steam used in the day."""
    lost = d("steam_main_heat_loss_per_metre") * length / 1000 * 24
    return lost / steam_heat_day()


def steam_heat_day():
    return d("steam_electric_energy_design_day") * d("generator_electric_efficiency")


def steam_cost(length=None):
    """USD per kg: electric generator beside the users, or fired boiler at `length` metres."""
    heat = steam_heat_day() / d("steam_design_day")              # kWh of heat per kg of steam
    if length is None:
        return heat / d("generator_electric_efficiency") * d("electricity_price")
    return heat / d("fuel_boiler_efficiency") * (1 + line_loss_ratio(length)) * FUEL_PRICE


def heat_per_kg():
    """kWh for 1 kg of steam, from enthalpies: evaporation, blowdown, make-up warmed to the feed temperature."""
    b, h = d("blowdown_fraction"), d("generator_heat_per_kg")
    return dict(generator=h / 3600, blowdown=b, feed_tank=d("feed_tank_heat_design_day") / d("steam_design_day"))


def pipe_loss(outside_mm, ins=0.040, k=0.045, h=10.0, steam=None, room=22.0):
    """W/m of an insulated pipe: conduction through mineral wool, then the outside film."""
    t = steam or d("generator_steam_temperature")
    r1, r2 = outside_mm / 2000, outside_mm / 2000 + ins
    return 2 * math.pi * (t - room) / (math.log(r2 / r1) / k + 1 / (h * r2))


def break_even_length():
    ratio = d("electricity_price") * d("fuel_boiler_efficiency") / (FUEL_PRICE * d("generator_electric_efficiency")) - 1
    return ratio * steam_heat_day() / (24 * d("steam_main_heat_loss_per_metre") / 1000)


# ---- tank --------------------------------------------------------------------------------
def tank_volume(reserve_hours):
    """Nominal tank: balancing volume + demand of the busiest `reserve_hours` hours."""
    q = d("permeate_hourly_demand")
    n = int(reserve_hours)
    reserve = max(sum(q[(i + j) % 24] for j in range(n)) for i in range(24))
    return math.ceil((d("tank_balancing_volume") + reserve) / d("tank_usable_fraction") - 1e-9), reserve


def cover_by_hour(volume):
    """Hours until the tank is empty if production stops at the start of each hour of the design day."""
    use, gone, out = d("permeate_hourly_demand"), d("tank_deficit_profile"), []
    for h in range(24):
        v, t, k = volume * d("tank_usable_fraction") - gone[h - 1], 0.0, h
        while v > use[k % 24]:
            v -= use[k % 24]
            t, k = t + 1, k + 1
        out.append(t + v / use[k % 24])
    return out


def water_age(volume):
    """Mean residence time, h: usable volume / mean flow."""
    return volume * d("tank_usable_fraction") / (d("permeate_design_day") / 24)


def time_to_limit(start, bad, limit, tau):
    return -tau * math.log(1 - (limit - start) / (bad - start))


# ---- pressure at the steam interface -----------------------------------------------------
def steam_pressure(main_flow, branch_flow, generator=None):
    """Pressure before the reducing valve. Density follows the pressure, so the fall is one of P squared:
    P5^2 = Pg^2 - 2 P0 [dPm (m/m0)^2 + dPb (mb/mb0)^2]; dPm, dPb belong to steam at P0. None: cannot pass."""
    p0 = d("generator_pressure")
    a = d("steam_main_pressure_drop") * (main_flow / d("steam_main_flow")) ** 2
    b = d("steam_branch_pressure_drop") * (branch_flow / d("steam_branch_flow")) ** 2
    square = (generator or p0) ** 2 - 2 * p0 * (a + b)
    return math.sqrt(square) if square > 0 else None


def guide_limit():
    """Lowest pressure before the reducing valve if the fall may be 10 percent of the GAUGE pressure."""
    return d("generator_pressure") - 0.10 * (d("generator_pressure") - d("atmospheric_pressure"))


def lowest_generator_pressure(generators):
    """Solved in time by the program of chapter 23, for the schedule of the design day."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ch23"))
    import ch23_demand
    import ch23_generator
    return min(ch23_generator.pressures(ch23_demand.series(d("schedule_start_minutes")), generators))


# ---- comparison --------------------------------------------------------------------------
def present_factor():
    i, n = d("discount_rate"), d("sterilizer_design_life")
    return (1 - (1 + i) ** -n) / i


def life_cost(price):
    return price * (1 + d("maintenance_cost_fraction") * present_factor())


def soft_tank(hours=SOFT_TANK_HOURS):
    """Nominal volume, installed price at the tank price per m3, hours of soft water saved in a year."""
    volume = math.ceil(d("softened_water_process_design_day") / 16 * hours / d("tank_usable_fraction"))
    lost = YEAR * off(d("pretreatment_mtbf"), d("pretreatment_mttr"))
    return volume, PRICE["tank"] / 6 * volume, lost * (1 - math.exp(-hours / d("pretreatment_mttr")))


def options(hourly=False):
    r = d("tank_reserve_hours")
    big, _ = tank_volume(BIG_RESERVE)
    r8 = BIG_RESERVE
    if hourly:
        r, r8 = cover_by_hour(d("permeate_tank_volume")), cover_by_hour(big)
    base = dialysis_hours(reserve=r)["sum"]
    v0 = d("permeate_tank_volume")
    u = off(d("pretreatment_mtbf"), d("pretreatment_mttr"))
    alone = YEAR * u
    pair = YEAR * group_off(1, 2, u, d("common_cause_fraction"), d("pretreatment_mttr"))
    rows = {
        "none": (0.0, base, v0, 1, 1, alone),
        "train": (PRICE["train"], dialysis_hours(train=1, reserve=r)["sum"], v0, 1, 1, alone),
        "line": (PRICE["line"], dialysis_hours(line=1, reserve=r)["sum"], v0, 0, 2, pair),
        "tank": (PRICE["tank"], dialysis_hours(reserve=r8)["sum"], big, 1, 1, alone),
    }
    return {k: dict(price=p, cost=life_cost(p), off=h, saved=base - h, volume=v, age=water_age(v),
                    single=s, trains=t, process=pr) for k, (p, h, v, s, t, pr) in rows.items()}


def scores(weights, leave_out=("train",)):
    """Weighted sum of values scaled from 0 (worst option) to 1 (best option). The dominated option is left out:
    its cost would set the end of the cost scale."""
    o = {k: v for k, v in options().items() if k not in leave_out}
    crit = {"cost": ("cost", -1), "hours": ("saved", 1), "age": ("age", -1), "service": ("single", -1), "growth": ("trains", 1)}
    value = {}
    for c, (field, sign) in crit.items():
        x = {k: sign * r[field] for k, r in o.items()}
        lo, hi = min(x.values()), max(x.values())
        value[c] = {k: (v - lo) / (hi - lo) for k, v in x.items()}
    return value, {k: sum(weights[c] * value[c][k] for c in weights) for k in o}


def with_cost_weight(w):
    rest = 1 - WEIGHTS["cost"]
    return {c: (w if c == "cost" else v * (1 - w) / rest) for c, v in WEIGHTS.items()}


def hour_price(a, b=None, soft=0.0, hourly=False):
    """Value of one avoided hour at which option a costs the same as option b (or doing nothing).
    `soft`: value of an hour of soft water relative to an hour of dialysis water."""
    o = options(hourly)
    gain = lambda k: o[k]["saved"] + soft * (o["none"]["process"] - o[k]["process"])  # noqa: E731
    dc = o[a]["cost"] - (o[b]["cost"] if b else 0)
    dh = gain(a) - (gain(b) if b else 0)
    return dc / (dh * present_factor())
