"""Chapter 1: the system of the running project, seen from one sterilization unit.

    python companion/ch01/ch01_system.py

Every number of the project is read by name from companion/design/.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "companion"))
sys.path.append(os.path.join(ROOT, "companion", "design"))
from bookdata import publish, read, write_output       # noqa: E402

DATA = os.path.join(ROOT, "diagrams", "data")


def r(key):
    return read("design", key)


# ---------------------------------------------------------------- water per unit
def water_per_unit():
    """Litres that ONE more unit needs, followed from the unit back to the well."""
    d = r("units_design_day")
    w = {"rinse": r("final_rinse_per_unit"),
         "steam": 1000 * r("makeup_water_design_day") / 1000 / d}
    w["permeate"] = (w["rinse"] + w["steam"]) * (1 + r("permeate_loss_fraction"))
    w["ro_feed"] = w["permeate"] / r("first_pass_recovery")
    w["concentrate"] = w["ro_feed"] - w["permeate"]
    w["pump"] = r("vacuum_pump_water_per_cycle") / r("units_per_cycle")
    w["cooling"] = r("exhaust_cooling_water_per_cycle") / r("units_per_cycle")
    w["washer"] = r("washer_soft_water_per_unit")
    w["process"] = w["pump"] + w["cooling"] + w["washer"]
    w["soft"] = w["ro_feed"] + w["process"]
    w["regeneration"] = w["soft"] * r("softener_waste_design_day") / r("softened_water_design_day")
    w["raw"] = w["soft"] + w["regeneration"]
    # three boundaries
    w["sterilizer_steam"] = r("steam_per_cycle") / r("units_per_cycle")
    w["at_sterilizer"] = w["sterilizer_steam"] + w["pump"] + w["cooling"]
    w["at_department"] = w["at_sterilizer"] + w["washer"] + w["rinse"]
    return w


# ---------------------------------------------------------------- capacity
# [start: capacity]
def units_from(capacity, fixed, per_unit):
    """Units a day that one component allows."""
    return (capacity - fixed) / per_unit


def weakest(limits):
    """Name and value of the smallest limit."""
    name = min(limits, key=limits.get)
    return name, limits[name]
# [end: capacity]


def permeate_terms(treatments=None):
    """Fixed permeate (m3/d), permeate of one treatment, permeate of one unit (m3)."""
    k = 1 + r("permeate_loss_fraction")
    fixed = k * (r("second_pass_concentrate_design_day") + r("manual_rinse_water"))
    per_treatment = k * r("dialysis_water_per_treatment") / 1000
    n = r("dialysis_treatments_design_day") if treatments is None else treatments
    return fixed, per_treatment, water_per_unit()["permeate"] / 1000, n


def limits(duty=None, ro_hours=None, treatments=None, regenerations=1.0):
    duty = r("sterilizers_duty") if duty is None else duty
    ro_hours = r("first_pass_run_hours") if ro_hours is None else ro_hours
    load = r("units_per_cycle")
    minutes = 60 * (r("sterilizer_day_end") - r("sterilizer_day_start") - r("daily_test_time"))
    use = r("sterilizer_time_efficiency")
    fixed, pt, pu, n = permeate_terms(treatments)
    ro_fixed = fixed + pt * n
    soft_day = regenerations * r("softener_resin_volume") * r("resin_working_capacity") / r("raw_hardness")
    soft_fixed = ro_fixed / r("first_pass_recovery") - r("second_pass_concentrate_design_day")
    steam_day = r("generators_duty") * r("generator_capacity") * minutes / 60
    return {
        "sterilizers": duty * minutes * use / r("sterilizer_occupied_time") * load,
        "ro": units_from(r("first_pass_permeate_flow") * ro_hours, ro_fixed, pu),
        "softener": units_from(soft_day, soft_fixed, water_per_unit()["soft"] / 1000),
        "crew": minutes * use / r("start_interval") * load,
        "steam": units_from(steam_day, r("steam_line_condensate") * minutes / 60,
                            water_per_unit()["sterilizer_steam"]),
    }


def revised_limits():
    """Units a day of four duty sterilizers and of the crew, with the revised cycle and start interval."""
    old, new = limits(), lambda key: read("revised_steam", key)
    return (old["sterilizers"] * r("sterilizer_occupied_time") / new("sterilizer_occupied_time"),
            old["crew"] * r("start_interval") / new("start_interval"))


def new_rooms(rooms):
    """Units of the design day that extra elective rooms add."""
    today = rooms * r("elective_cases_per_room") * r("units_per_case")
    return today, today * r("workload_growth_factor") * r("peak_day_factor") * (1 + r("emergency_reserve_fraction"))


def need_with_rooms(rooms=4, growth=None):
    """Units of the busiest day, 10 percent reserve included, when all rooms work; growth 1 = opening."""
    growth = r("workload_growth_factor") if growth is None else growth
    return ((r("units_per_day") + new_rooms(rooms)[0]) * growth * r("peak_day_factor")
            * (1 + r("emergency_reserve_fraction")))


def chamber_steam_per_unit():
    """Steam that enters the chamber for one unit (kg); the jacket runs by the clock, not by the unit."""
    return (sum(r("steam_pulse_masses")) + r("steam_heating_mass")) / r("units_per_cycle")


def treatments_left(units, ro_hours=None):
    """Dialysis treatments a day that remain possible beside `units`."""
    hours = r("first_pass_run_hours") if ro_hours is None else ro_hours
    fixed, pt, pu, _ = permeate_terms()
    return (r("first_pass_permeate_flow") * hours - fixed - pu * units) / pt


# ---------------------------------------------------------------- the day, minute by minute
def day_flow(units, duty, interval=None):
    """Starts (min) and steam to the sterilizers in every minute (kg/h): the project's own schedule program."""
    from design_cycle import cycle_minutes
    from design_fleet import simulate
    keys = ("steam_pulse_masses", "steam_heating_mass", "sterilizer_occupied_time")
    one = cycle_minutes({k: r(k) for k in keys})
    occ, h0 = int(r("sterilizer_occupied_time")), r("sterilizer_day_start")
    starts, queue = simulate(units, r("arrival_profile"), duty, occ, r("units_per_cycle"),
                             interval or r("start_interval"), h0, int((h0 + r("daily_test_time")) * 60))
    flow = [0.0] * 1920
    for s in starts:
        for i, x in enumerate(one):
            flow[s + i] += x
    return starts, [x + (r("jacket_steam_flow") * duty if h0 * 60 <= i < 1440 else 0) for i, x in enumerate(flow)]


def schedule(units, duty, interval=None):
    """Last load out (h), highest quarter-hour steam (kg/h), number of loads."""
    starts, flow = day_flow(units, duty, interval)
    return ((starts[-1] + r("sterilizer_occupied_time")) / 60, max(sum(flow[i:i + 15]) / 15 for i in range(1905)),
            len(starts))


def stored_steam_needed(flow):
    """Largest shortage (kg) of steam above what the duty generators make and the pipes leave over."""
    net = r("generators_duty") * r("generator_capacity") - r("steam_line_condensate")
    short = worst = 0.0
    for q in flow:
        short = max(0.0, short + (q - net) / 60)
        worst = max(worst, short)
    return worst


def tank_deficit(units):
    """Water missing from a full permeate tank at the worst hour, m3; hourly demand scaled."""
    base, extra = r("permeate_hourly_demand"), units - r("units_design_day")
    arrive = r("arrival_profile")
    k = 1 + r("permeate_loss_fraction")
    mk = water_per_unit()["steam"] / 1000
    rinse = r("final_rinse_per_unit") / 1000
    steam = r("steam_hourly_profile")
    prof = [base[h] + k * extra * (rinse * arrive[(h + 1) % 24] + mk * steam[h] / sum(steam)) for h in range(24)]
    left = worst = 0.0
    for h in list(range(24)) * 3:
        left = max(0.0, left + prof[h] - r("first_pass_permeate_flow"))
        worst = max(worst, left)
    reserve = max(sum(prof[(h + j) % 24] for j in range(int(r("tank_reserve_hours")))) for h in range(24))
    return worst, reserve, sum(prof)


# ---------------------------------------------------------------- tests of samples, availability
def miss(fraction, n):
    """Chance that n packs, taken at random, show no fault although `fraction` are faulty."""
    return (1 - fraction) ** n


def sample_size(fraction, confidence):
    return math.log(1 - confidence) / math.log(1 - fraction)


def at_least(need, installed, a):
    return sum(math.comb(installed, k) * a ** k * (1 - a) ** (installed - k) for k in range(need, installed + 1))


GROUPS = ("sterilizer", "generator", "first_pass", "pretreatment", "power")


def series():
    out = 1.0
    for g in GROUPS:
        out *= r(f"{g}_group_availability")
    return out


def main():
    w = water_per_unit()
    write_output(__file__, "a_water", [f"{k:18s} {v:9.4f} L/unit" for k, v in w.items()])
    print()
    out = []
    for name, args in (("today: 4 duty, RO 18 h", {}), ("5 duty", dict(duty=5)), ("6 duty", dict(duty=6)),
                       ("5 duty, RO 19 h", dict(duty=5, ro_hours=19)), ("6 duty, RO 19 h", dict(duty=6, ro_hours=19)),
                       ("6 duty, RO 19 h, 2 regenerations", dict(duty=6, ro_hours=19, regenerations=2)),
                       ("4 duty, 84 treatments", dict(treatments=84))):
        lim = limits(**args)
        out.append(name)
        out.append("   " + " ".join(f"{k} {v:.1f}" for k, v in lim.items()))
        out.append("   weakest: %s %.1f" % weakest(lim))
    fixed, pt, pu, n = permeate_terms()
    out += [f"fixed {fixed:.4f} m3/d, treatment {pt:.4f}, unit {pu:.6f}, ratio {pt / pu:.2f}",
            f"fixed with {n} treatments {fixed + n * pt:.4f} m3/d",
            "four more rooms: %.1f units today, %.2f on the design day" % new_rooms(4)]
    need = r("units_design_day") + new_rooms(4)[1]
    out += [f"needed {need:.2f}; treatments possible beside it {treatments_left(need):.2f}",
            f"treatments beside the design day {treatments_left(r('units_design_day')):.2f}",
            f"dialysis / permeate {(r('dialysis_water_design_day') + r('second_pass_concentrate_design_day')) * 1.03 / r('permeate_design_day'):.3f}"]
    make = 1000 * r("makeup_water_design_day") / 1000 / r("units_design_day")
    extra = chamber_steam_per_unit() * (1 + r("blowdown_fraction"))
    lim, busy = limits(), 15
    start = need_with_rooms(growth=1)
    rinse = (1 + r("permeate_loss_fraction")) * (10.5 + make)
    out += [f"make-up of a mean unit {make:.3f} L, of one more unit {extra:.3f} L"]
    for d in (4, 6):
        net = r("generators_duty") * r("generator_capacity") - r("steam_line_condensate") - d * r("jacket_steam_flow")
        out.append(f"steam limit with the jackets of {d} machines counted as fixed {net * busy / chamber_steam_per_unit():.0f}")
    out += [f"busiest day at opening with four rooms {start:.1f}; {lim['sterilizers']:.1f} is passed after "
            f"{math.log(lim['sterilizers'] / start) / math.log(1 + r('workload_growth_rate')):.1f} a",
            f"final rinse 10.5 L: permeate {rinse:.2f} L, RO limit {(21.6 - fixed - n * pt) / rinse * 1000:.1f}",
            "crew limit, start every 10 to 14 min: " + " ".join(f"{765 / g * r('units_per_cycle'):.1f}" for g in range(10, 15)),
            f"4 machines without any waiting {lim['sterilizers'] / r('sterilizer_time_efficiency'):.0f}",
            "revised cycle and interval: 4 machines {:.1f}, crew {:.1f}".format(*revised_limits())]
    write_output(__file__, "b_capacity", out)
    print()
    out = []
    for u, m, gap in ((r("units_design_day"), 4, 10), (need, 4, 10), (need, 5, 10), (need, 5, 11),
                      (need, 5, 12), (need, 5, 13), (need, 5, 14), (need, 4, 14), (need, 6, 10)):
        end, q15, loads = schedule(u, m, gap)
        d, res, day = tank_deficit(u)
        flow = day_flow(u, m, gap)[1]
        out.append(f"{u:6.1f} units {m} duty, start every {gap}: {loads} loads, end {end:.2f} h, {q15:.1f} kg/h")
        out.append(f"     with pipes {q15 + r('steam_line_condensate'):.1f}, highest minute {max(flow):.0f}, "
                   f"from stored heat {stored_steam_needed(flow):.2f} kg")
        if gap == 10:
            hours = r("tank_reserve_hours") * (r("permeate_tank_volume") * r("tank_usable_fraction") - d) / res
            out.append(f"     permeate {day:.2f} m3/d, tank deficit {d:.2f} + reserve {res:.2f} m3 = {hours:.2f} h")
    mean, line = r("steam_mean_flow_sterilizer"), r("steam_line_condensate")
    out.append(f"5 busy machines {5 * mean:.1f}, with pipes {5 * mean + line:.1f}; mean of the day with {need:.1f} units "
               f"{need * r('steam_per_cycle') / r('units_per_cycle') / 15 + line:.1f}")
    out.append(f"generators / margin {80 / r('generator_margin'):.1f} kg/h; tank usable "
               f"{r('permeate_tank_volume') * r('tank_usable_fraction'):.2f} m3")
    write_output(__file__, "c_schedule", out)
    print()
    a = r("sterilizer_mtbf") / (r("sterilizer_mtbf") + r("sterilizer_mttr"))
    out = [f"miss 0.001, 20 packs {miss(.001, 20):.4f}; packs for 95 % {sample_size(.001, .95):.1f}",
           f"one sterilizer {a:.5f}; 4 of 4 {at_least(4, 4, a):.4f}; 4 of 5 {at_least(4, 5, a):.5f}",
           f"5 of 5 {at_least(5, 5, a):.4f}; 5 of 6 {at_least(5, 6, a):.5f}",
           f"series {series():.5f}; hours lost in 350 days of 16 h {(1 - series()) * 350 * 16:.1f}",
           f"PV of the chamber {r('chamber_design_pressure') * 10 * r('chamber_volume') * 1000:.0f} bar L"]
    write_output(__file__, "d_chance", out)
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "ch01-limits.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["row", "now", "six"])
        now, six = limits(), limits(duty=6)
        for i, k in enumerate(("steam", "crew", "softener", "ro", "sterilizers")):
            c.writerow([i, round(now[k], 1), round(six[k], 1)])
    with open(os.path.join(DATA, "ch01-miss.csv"), "w", newline="\n") as fh:
        c = csv.writer(fh, lineterminator="\n")
        c.writerow(["n", "a", "b", "d"])
        for n in list(range(0, 100, 5)) + list(range(100, 3001, 50)):
            c.writerow([n, *(round(100 * miss(f, n), 3) for f in (.01, .001, .0001))])
    row = lambda v, u, note: dict(value=float(f"{v:.5g}"), unit=u, note=note, tag="computed",
                                  source="companion/ch01/ch01_system.py", retrieved="2026-12-25")
    publish("ch01", {
        "raw_water_per_extra_unit": row(w["raw"], "L/unit", "raw water that one more sterilization unit needs"),
        "permeate_per_extra_unit": row(w["permeate"], "L/unit", "permeate of one more unit: rinse, steam, losses"),
        "units_limit_of_ro_plant": row(limits()["ro"], "units/d", "units a day the RO plant allows beside 72 treatments"),
        "units_limit_of_sterilizers": row(limits()["sterilizers"], "units/d", "units a day of four duty sterilizers"),
    })


if __name__ == "__main__":
    main()
