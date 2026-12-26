"""Chapter 20: stops, random days, chamber sizes, sensitivity, space and people."""
import functools
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "design")]

import ch20_schedule as sc  # noqa: E402
from ch20_schedule import d  # noqa: E402

READY = sc.ready_times(sc.UNITS, sc.PER_LOAD, sc.PROFILE)


# --- a stop of all machines ---------------------------------------------------------------------
def after_stop(begin, end, machines, interval, ready=READY):
    """Loads in process at `begin` are lost and done again; everything restarts at `end`."""
    before = [s for s in sc.schedule(ready, machines, sc.OCCUPIED, 0, sc.FIRST, grid=True)
              if s + sc.OCCUPIED <= begin]
    rest = [max(r, end) for r in ready[len(before):]]
    return before + sc.schedule(rest, machines, sc.OCCUPIED, interval, end, grid=True)


# --- one waiting line, one machine --------------------------------------------------------------
def line_wait(use, service, spread):
    """Mean wait before service: use x residual / (1 - use). spread 0: every service equally
    long, residual = service/2; spread 1: exponential services, residual = service."""
    return use * service * (1 + spread) / 2 / (1 - use)


@functools.lru_cache(maxsize=None)
def simulate_line(use, service, loads, seed, exponential=False):
    """Single machine, random arrivals: Lindley's step W' = max(0, W + service - gap)."""
    rng = random.Random(seed)
    wait = total = 0.0
    for _ in range(loads):
        total += wait
        length = rng.expovariate(1 / service) if exponential else service
        wait = max(0.0, wait + length - rng.expovariate(use / service))
    return total / loads


# --- random days ----------------------------------------------------------------------------------
def random_day(rng, machines, delay, repeat, set_size=2.5, interval=sc.INTERVAL, cut=math.inf):
    """Sets of `set_size` units arrive one by one at random; the turnaround of each load is
    lengthened by an exponential delay; a share `repeat` of the loads is done twice.
    No load starts after minute `cut`; if a machine is free at that minute, a load that is not
    full starts. Returns mean wait, longest wait, last load out, units left for the morning."""
    mean = sc.UNITS / set_size
    number = max(1, round(rng.gauss(mean, math.sqrt(mean))))
    times = sorted(60 * h + 60 * rng.random()
                   for h in rng.choices(range(24), weights=sc.PROFILE, k=number))
    n = sc.loads(number * set_size, sc.PER_LOAD, 1.0)
    ready = [times[min(number, math.ceil(sc.PER_LOAD * k / set_size - 1e-9)) - 1] for k in range(1, n + 1)]
    free, ends, waits, last = [sc.FIRST] * machines, [], [], -1e9
    for r in ready:
        i = min(range(machines), key=lambda j: free[j])
        s = max(r, free[i], last + interval)
        if s > cut:
            break
        waits.append(s - r)
        occupied = sc.OCCUPIED * (2 if rng.random() < repeat else 1)
        occupied += rng.expovariate(1 / delay) if delay else 0
        free[i], last = s + occupied, s
        ends.append(s + occupied)
    left = 0.0
    if cut < math.inf:
        ready_by_cut = set_size * sum(1 for t in times if t <= cut) - sc.PER_LOAD * len(ends)
        if ready_by_cut > 1e-9 and min(free) <= cut and last + interval <= cut:
            ends.append(cut + sc.OCCUPIED + (rng.expovariate(1 / delay) if delay else 0))
        left = max(0.0, number * set_size - sc.PER_LOAD * len(ends))
        if ready_by_cut > 1e-9 and ends[-1] >= cut + sc.OCCUPIED and len(ends) > len(waits):
            left = number * set_size - sc.PER_LOAD * len(waits) - min(sc.PER_LOAD, ready_by_cut)
    return sum(waits) / len(waits), max(waits), max(ends), left


@functools.lru_cache(maxsize=None)
def random_days(machines, delay, repeat, days=2000, seed=20, interval=sc.INTERVAL, cut=math.inf):
    rng = random.Random(seed)
    out = [random_day(rng, machines, delay, repeat, interval=interval, cut=cut) for _ in range(days)]
    pick = lambda j, q: sorted(x[j] for x in out)[int(q * days)]                     # noqa: E731
    return {"mean_wait": sum(x[0] for x in out) / days, "longest_wait_90": pick(1, 0.9),
            "end_median": pick(2, 0.5), "end_90": pick(2, 0.9),
            "left_median": pick(3, 0.5), "left_90": pick(3, 0.9)}


# --- spare machines -------------------------------------------------------------------------------
def at_least(k, n, a):
    """Chance that at least k of n independent machines work, each with chance a."""
    return sum(math.comb(n, j) * a ** j * (1 - a) ** (n - j) for j in range(k, n + 1))


def machine_availability():
    up, down = d("sterilizer_mtbf"), d("sterilizer_mttr")
    return up / (up + down)


# --- needed machines and sensitivity --------------------------------------------------------------
BASE = dict(elective_cases_per_room=d("elective_cases_per_room"), units_per_case=d("units_per_case"),
            workload_growth_rate=d("workload_growth_rate"), peak_day_factor=d("peak_day_factor"),
            emergency_reserve_fraction=d("emergency_reserve_fraction"), fill=sc.FILL,
            efficiency=sc.EFFICIENCY, occupied=sc.OCCUPIED)

BANDS = [("fill", 0.95, 0.50), ("units_per_case", 2.0, 3.0), ("elective_cases_per_room", 3.0, 5.0),
         ("workload_growth_rate", 0.01, 0.03), ("occupied", 46.0, 66.0), ("efficiency", 0.95, 0.75),
         ("emergency_reserve_fraction", 0.0, 0.2), ("peak_day_factor", 1.15, 1.35)]


def design_units(v):
    cases = d("elective_rooms") * v["elective_cases_per_room"] + d("emergency_cases_per_day")
    day = (cases * v["units_per_case"] + d("hospital_beds") * d("bed_occupancy") * d("ward_units_per_occupied_bed")
           + d("other_units_per_day"))
    growth = (1 + v["workload_growth_rate"]) ** d("workload_growth_years")
    return day * growth * v["peak_day_factor"] * (1 + v["emergency_reserve_fraction"])


def machines_needed(**change):
    """Not rounded: (units / units per load) / loads of one machine."""
    v = dict(BASE, **change)
    return (design_units(v) / (sc.PLACES * v["fill"])) / sc.machine_capacity(sc.HOURS, v["efficiency"], v["occupied"])


def day_with(machines=4, **change):
    """(last load out, largest queue in units) if the fleet stays as it is and one input changes."""
    v = dict(BASE, **change)
    units, per = design_units(v), sc.PLACES * v["fill"]
    starts = sc.schedule(sc.ready_times(units, per, sc.PROFILE), machines, v["occupied"], 0, sc.FIRST, grid=True)
    return starts[-1] + v["occupied"], sc.largest_queue(starts, units, sc.PROFILE, per)[0]


def growth_years(machines):
    """Years until the design day needs all of `machines`, from today's units."""
    today = d("units_per_day") * d("peak_day_factor") * (1 + d("emergency_reserve_fraction"))
    room = machines * d("cycles_per_sterilizer_day") * sc.PER_LOAD
    return math.log(room / today) / math.log(1 + d("workload_growth_rate"))


# --- chamber sizes ---------------------------------------------------------------------------------
class Changed:
    """The design programs, with some inputs replaced."""

    def __new__(cls, **change):
        from design_base import Book
        import design_cycle
        import design_site
        import design_vessel
        import design_workload

        class Other(Book):
            def assume(self, key, value, *rest):
                return super().assume(key, change.get(key, value), *rest)

        b = Other("herat")
        design_site.site(b)
        design_workload.workload(b)
        b.assume("exposure_temperature", d("exposure_temperature"), "C", "", "", 19)
        import steam
        p = b.compute("exposure_pressure", steam.p_sat(b["exposure_temperature"]), "kPa abs", "", "", 19)
        b.compute("exposure_pressure_gauge", p - b["atmospheric_pressure"], "kPa gauge", "", "", 19)
        design_vessel.vessel(b)
        design_cycle.cycle(b)
        return b


def steam_of_load(units):
    """Steam of one cycle of the project chamber when it holds `units` units."""
    return Changed(chamber_units=units)["steam_per_cycle"]


def chamber_option(deep):
    """Chamber of the same cross-section, `deep` units deep (4 units in each layer)."""
    places = 4 * deep
    full = Changed(chamber_units=places, chamber_inside_length=600.0 * deep + 150)
    n = sc.loads(sc.UNITS, places, sc.FILL)
    duty = sc.duty_machines(n, d("cycles_per_sterilizer_day"))
    ready = sc.ready_times(sc.UNITS, places * sc.FILL, sc.PROFILE)
    starts = sc.schedule(ready, duty, sc.OCCUPIED, 0, sc.FIRST, grid=True)
    less = sc.schedule(ready, duty - 1, sc.OCCUPIED, 0, sc.FIRST, grid=True)
    ruled = sc.schedule(ready, duty, sc.OCCUPIED, 14, sc.FIRST, grid=True)
    pulse = max(60 * m / d("pulse_time") for m in full["steam_pulse_masses"])
    heating = 60 * full["steam_heating_mass"] / d("heating_time")
    return {"places": places, "loads": n, "duty": duty, "steam_unit": full["steam_per_cycle"] / places,
            "steam_day": n * full["steam_per_cycle"], "volume": full["chamber_volume"],
            "wait": sc.mean_wait(starts, sc.UNITS, sc.PROFILE, places * sc.FILL),
            "end_one_less": less[-1] + sc.OCCUPIED, "end_14": ruled[-1] + sc.OCCUPIED,
            "pulse": pulse, "heating": heating, "jacket": full["jacket_steam_flow"], "starts_per_hour": max(
                sum(1 for s in starts if h <= s / 60 < h + 1) for h in range(24))}


# --- space, people, carriages ------------------------------------------------------------------------
CLEARANCE = 1000.0          # mm, SHTM 2010 part 2, paragraph 5.10
COOLING = 45.0              # min, our assumption: a carriage stands and cools after unloading


def front_width(machines):
    """Width of the machine wall (m): machines and one service gap at each side of each."""
    body = d("jacket_inside_diameter") + 2 * d("jacket_wall_nominal") + 2 * d("jacket_insulation_thickness")
    return (machines * body + (machines + 1) * CLEARANCE) / 1000


def carriages(starts, occupied=sc.OCCUPIED):
    queue = math.ceil(sc.largest_queue(starts, sc.UNITS, sc.PROFILE, sc.PER_LOAD)[0] / sc.PER_LOAD)
    inside = max(sum(1 for s in starts if s <= t + 1e-9 < s + occupied) for t in starts)
    ends = [s + occupied for s in starts]
    cooling = max(sum(1 for e in ends if e <= t < e + COOLING) for t in ends)
    return queue, inside, cooling
