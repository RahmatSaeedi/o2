"""Chapter 20: from units to loads, the capacity of a fleet, and the schedule of one day.

Times are minutes after midnight. Every load k obeys one relation:

    start(k) = max( ready(k), first machine free, start(k-1) + interval )

`ready(k)` is the moment at which the k-th load is full. The project values are read from
companion/design/ by name; this module calculates the fleet values again by its own road.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from bookdata import read  # noqa: E402


def d(name):
    return read("design", name)


# --- loads and capacity ------------------------------------------------------------------------
def loads(units, places, fill):
    """Loads of a day: units / (places x filling), rounded up."""
    return math.ceil(units / (places * fill) - 1e-9)


def machine_capacity(hours, efficiency, occupied):
    """Loads that one machine can do in `hours` h, when `occupied` min pass from load to load."""
    return 60 * hours * efficiency / occupied


def duty_machines(number_of_loads, per_machine):
    return math.ceil(number_of_loads / per_machine - 1e-9)


def memorandum_capacity(places, fill, open_hours, use, cycle):
    """SHTM 2010 part 2, paragraph 3.34: units per week (or per day) of one sterilizer."""
    return 60 * places * fill * open_hours * use / cycle


# --- arrivals ----------------------------------------------------------------------------------
def arrived(t, units, profile):
    """Units that have arrived up to minute t (constant rate inside each hour)."""
    if t <= 0:
        return 0.0
    whole = min(int(t // 60), 24)
    part = profile[whole] * (t - 60 * whole) / 60 if whole < 24 else 0.0
    return units * (sum(profile[:whole]) + part)


def ready_time(amount, units, profile):
    """Minute at which `amount` units have arrived (inverse of `arrived`)."""
    total = 0.0
    for h, share in enumerate(profile):
        new = units * share
        if new > 0 and total + new >= amount - 1e-9:
            return 60 * h + 60 * (amount - total) / new
        total += new
    raise ValueError("not so many units in the day")


def ready_times(units, per_load, profile):
    n = loads(units, per_load, 1.0)
    return [ready_time(min(per_load * k, units), units, profile) for k in range(1, n + 1)]


# --- the schedule ------------------------------------------------------------------------------
def schedule(ready, machines, occupied, interval=0.0, open_at=480.0, grid=False):
    """First come, first served. `machines` = number, or list of the minutes at which each
    machine becomes free for the first time (math.inf = never). grid=True starts loads on
    whole minutes, as the minute clock of companion/design does."""
    free = [open_at] * machines if isinstance(machines, int) else [max(open_at, x) for x in machines]
    starts, last = [], -math.inf
    for r in ready:
        i = min(range(len(free)), key=lambda j: free[j])
        s = max(r, free[i], last + interval)
        if grid:
            s = math.ceil(s - 1 - 1e-6) if r >= max(free[i], last + interval) else s
        starts.append(s)
        free[i] = s + occupied
        last = s
    return starts


def minute_clock(units, profile, machines, occupied, per_load, interval, first=480):
    """The same day, simulated minute by minute (second road; units flow in continuously)."""
    waiting, free, starts, largest, nxt, left = 0.0, [first] * machines, [], 0.0, 0, units
    for minute in range(0, 3000):
        new = units * profile[minute // 60] / 60 if minute < 1440 else 0.0
        waiting, left = waiting + new, left - new
        idle = [i for i in range(machines) if free[i] <= minute]
        if idle and minute >= nxt and (waiting >= per_load - 1e-9 or (left < 1e-6 and waiting > 1e-6)):
            starts.append(minute)
            waiting -= min(waiting, per_load)
            free[idle[0]] = minute + occupied
            nxt = minute + interval
        largest = max(largest, waiting)
        if left < 1e-6 and waiting < 1e-6:
            break
    return starts, largest


def waiting_units(t, starts, units, profile, per_load):
    gone = min(units, per_load * sum(1 for s in starts if s <= t))
    return max(0.0, arrived(t, units, profile) - gone)


def largest_queue(starts, units, profile, per_load):
    """The queue is largest just before a start."""
    best = (0.0, 0.0)
    for k, s in enumerate(starts):
        q = min(arrived(s, units, profile), units) - per_load * k
        best = max(best, (q, s))
    return best


def mean_wait(starts, units, profile, per_load):
    """Mean waiting time of a unit (min): area between the two cumulative curves / units."""
    area, t, step = 0.0, 0.5, 1.0
    while t < max(starts) + 1:
        area += waiting_units(t, starts, units, profile, per_load) * step
        t += step
    return area / units


# --- project ------------------------------------------------------------------------------------
UNITS, PROFILE = d("units_design_day"), d("arrival_profile")
PLACES, FILL = d("chamber_units"), d("load_fill_fraction")
OCCUPIED, CYCLE = d("sterilizer_occupied_time"), d("cycle_time")
OPEN, CLOSE, TEST = d("sterilizer_day_start"), d("sterilizer_day_end"), d("daily_test_time")
EFFICIENCY, INTERVAL = d("sterilizer_time_efficiency"), d("start_interval")
PER_LOAD = PLACES * FILL
HOURS = CLOSE - OPEN - TEST
FIRST = 60 * (OPEN + TEST)


def fleet():
    """The values of which this chapter is the owner, by the relations of the text."""
    n = loads(UNITS, PLACES, FILL)
    cap = machine_capacity(HOURS, EFFICIENCY, OCCUPIED)
    duty = duty_machines(n, cap)
    total = duty + d("sterilizers_standby")
    starts = schedule(ready_times(UNITS, PER_LOAD, PROFILE), duty, OCCUPIED, INTERVAL, FIRST, grid=True)
    today, later = d("units_per_day") / PER_LOAD, d("units_per_day_design_year") / PER_LOAD
    return {
        "units_per_cycle": PER_LOAD, "cycles_design_day": n, "cycles_today": today,
        "cycles_design_year_mean": later, "cycles_per_sterilizer_day": cap,
        "sterilizers_duty": duty, "sterilizers_total": total,
        "sterilizer_utilisation_design_day": n * OCCUPIED / (duty * 60 * HOURS),
        "sterilizer_utilisation_today": today * OCCUPIED / (total * 60 * HOURS),
        "schedule_start_minutes": starts,
        "schedule_starts_per_hour": [sum(1 for s in starts if s // 60 == h) for h in range(24)],
        "schedule_largest_queue": largest_queue(starts, UNITS, PROFILE, PER_LOAD)[0],
        "schedule_last_load_end": (starts[-1] + OCCUPIED) / 60,
        "schedule_most_running": max(sum(1 for s in starts if s <= t < s + OCCUPIED) for t in starts),
    }


def clock(minutes):
    """Minutes after midnight as hh:mm (24:xx and more = after midnight)."""
    m = int(round(minutes))
    return f"{m // 60:02d}:{m % 60:02d}"
