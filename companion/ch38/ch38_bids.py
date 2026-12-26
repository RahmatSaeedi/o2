"""Chapter 38: three offers for five sterilizers brought to one basis, and what each costs over the design life.

The offers are invented. Project values are read by name from companion/design (never typed here).
"""
import functools
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from bookdata import read              # noqa: E402
from steam import p_sat, saturated, t_sat    # noqa: E402


@functools.lru_cache(maxsize=None)
def D(key):
    return read("design", key)


# price in USD for one machine; times in min; steam kg/cycle; water L/cycle; electricity kWh/cycle
OFFERS = {
    "A": dict(price=62000, cycle=44, loading=10, basis="empty", dry=6, heat=3, steam=8.6, water=235, power=1.9,
              service=2500, outside=23000),
    "B": dict(price=74000, cycle=46, loading=10, basis="project", dry=20, heat=5, steam=12.4, water=250, power=1.9,
              service=2400, outside=0),
    "C": dict(price=68000, cycle=45, loading=10, basis="project", dry=20, heat=5, steam=13.6, water=190, power=2.2,
              service=2900, outside=11000),
}
EXTRA_MACHINE_WORKS = 12000    # USD, connections and room for each machine above five (invented)


def load_steam(dt=None):
    """Steam that condenses to warm the load: C dT / h_fg at 134 C, kg."""
    dt = D("exposure_temperature") - D("room_temperature") if dt is None else dt
    return D("load_heat_capacity") * dt / saturated(t=D("exposure_temperature")).hfg


def jacket_steam(minutes):
    return D("jacket_steam_flow") * minutes / 60


def same_basis(o):
    """Occupied time (min) and steam (kg/cycle) of one offer on the basis of the project."""
    t, m = o["cycle"] + o["loading"], o["steam"]
    if o["basis"] == "empty":
        t += D("drying_time") - o["dry"] + D("heating_time") - o["heat"]
        m += load_steam() + jacket_steam(t)
    return t, m


def usable_minutes():
    """Minutes in which one machine can really be used on the design day."""
    return (D("sterilizer_day_end") - D("sterilizer_day_start") - D("daily_test_time")) * 60 * D("sterilizer_time_efficiency")


def duty(occupied):
    return math.ceil(D("cycles_design_day") * occupied / usable_minutes())


def longest_time(n):
    """Longest occupied time with which n machines still carry the design day."""
    return n * usable_minutes() / D("cycles_design_day")


def extra_minutes():
    """Minutes that the revised cycle adds (fourth evacuation, longer holding); asked of every bidder."""
    return read("revised_steam", "sterilizer_occupied_time") - D("sterilizer_occupied_time")


def revised(name):
    """(occupied min, machines needed as a fraction, machines to buy) with the revised cycle; no spare on the design day."""
    t = same_basis(OFFERS[name])[0] + extra_minutes()
    need = D("cycles_design_day") * t / usable_minutes()
    return t, need, math.ceil(need)


def cost_with(name, machines):
    """Present worth over the design life if `machines` are enough and no extra room is built."""
    o, c = OFFERS[name], cost(name)
    year = cycles_per_year() * sum(c["per_cycle"]) + machines * o["service"]
    return machines * o["price"] + o["outside"] + worth(D("discount_rate"), D("sterilizer_design_life")) * year


def cycles_per_year():
    return D("cycles_design_year_mean") * D("working_days_per_year")


def worth(rate, years):
    return years if rate == 0 else (1 - (1 + rate) ** -years) / rate


def steam_price():
    return D("steam_electric_energy_per_kg") * D("electricity_price")


def cost(name, corrected=True, rate=None, years=None):
    o = OFFERS[name]
    if corrected:
        t, m = same_basis(o)
        n = duty(t) + D("sterilizers_standby")
        out = o["outside"] + EXTRA_MACHINE_WORKS * max(0, n - D("sterilizers_total"))
    else:
        t, m, n, out = o["cycle"] + o["loading"], o["steam"], D("sterilizers_total"), 0
    per_cycle = (m * steam_price(), o["power"] * D("electricity_price"), o["water"] / 1000 * D("water_price"))
    year = cycles_per_year() * sum(per_cycle) + n * o["service"]
    f = worth(D("discount_rate") if rate is None else rate, D("sterilizer_design_life") if years is None else years)
    first = n * o["price"] + out
    return dict(minutes=t, steam=m, machines=n, purchase=n * o["price"], outside=out, first=first,
                per_cycle=per_cycle, year=year, total=first + f * year)


def years_to_equal(first, second, rate):
    """Years after which the dearer purchase (second) with the smaller yearly cost has paid its difference back."""
    f = (second["first"] - first["first"]) / (first["year"] - second["year"])
    return f, -math.log(1 - f * rate) / math.log(1 + rate)


def score(prices, technical, weight=0.6):
    low = min(prices.values())
    return {k: 100 * weight * low / prices[k] + (1 - weight) * technical[k] for k in prices}


def true_temperature(gauge_set):
    """Saturation temperature in Herat if the controller holds a gauge pressure (kPa)."""
    return t_sat(D("atmospheric_pressure") + gauge_set)


def gauge_at_sea_level():
    return p_sat(D("exposure_temperature")) - 101.325


def evacuation_time(suction):
    """Minutes from the pressure of the site to the lowest pulse pressure, constant suction volume flow (m3/h)."""
    return 60 * D("chamber_volume") / suction * math.log(D("atmospheric_pressure") / D("pulse_low_pressure"))


def drying_left_out(o):
    """Power (kWh) and water (L) of one cycle for the drying and heating minutes that a sheet leaves out.
    Pump during drying, controls 0.5 kW all the time (rule of companion/design/design_cycle.py)."""
    dry, heat = D("drying_time") - o["dry"], D("heating_time") - o["heat"]
    return D("vacuum_pump_power") * dry / 60 + 0.5 * (dry + heat) / 60, D("vacuum_pump_fresh_water") * dry


def day_end(occupied, machines):
    """Second route: the minute schedule of the project (companion/design/design_fleet.py) with another occupied time."""
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "design"))
    from design_fleet import simulate
    starts, queue = simulate(D("units_design_day"), D("arrival_profile"), machines, int(occupied), D("units_per_cycle"),
                             D("start_interval"), int(D("sterilizer_day_start")),
                             int((D("sterilizer_day_start") + D("daily_test_time")) * 60))
    return (starts[-1] + occupied) / 60, queue, len(starts)


def poisson_more_than(s, mean):
    return 1 - math.exp(-mean) * sum(mean ** k / math.factorial(k) for k in range(s + 1))
