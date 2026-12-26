"""Chapter 20: demand of the fleet in time. Demand of the fleet = sum over the loads of the
demand of one cycle, shifted to the start of that load:  G(t) = sum_k g(t - start_k) + base.

One cycle is a list of one-minute means, minute 0 = loading begins (phases of chapter 19).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]

from ch20_schedule import CYCLE, OCCUPIED, d  # noqa: E402

LOAD, EVAC, PULSE = d("loading_time"), d("evacuation_time"), d("pulse_time")
HEAT, HOLD, OUT, DRY = d("heating_time"), d("exposure_time"), d("exhaust_time"), d("drying_time")
PULSES = int(d("vacuum_pulses"))
JACKET = d("jacket_steam_flow")
CONTROL_POWER = 0.5                    # kW, the constant of companion/design/design_cycle.py


def phases():
    """[(name, first minute, last minute)] of the occupied time."""
    out, t = [("loading", 0.0, LOAD)], LOAD
    for _ in range(PULSES):
        out += [("evacuation", t, t + EVAC), ("pulse", t + EVAC, t + EVAC + PULSE)]
        t += EVAC + PULSE
    for name, long in (("heating", HEAT), ("exposure", HOLD), ("exhaust", OUT), ("drying", DRY)):
        out.append((name, t, t + long))
        t += long
    return out + [("air", t, t + d("air_time"))]


def steam_windows():
    """[(first, last, flow in kg/h)] of the steam admissions to the chamber."""
    masses = list(d("steam_pulse_masses")) + [d("steam_heating_mass")]
    spans = [(a, b) for name, a, b in phases() if name in ("pulse", "heating")]
    return [(a, b, 60 * m / (b - a)) for m, (a, b) in zip(masses, spans)]


def pump_windows():
    return [(a, b, 1.0) for name, a, b in phases() if name in ("evacuation", "exhaust", "drying")]


def cooling_windows():
    """Our assumption: exhaust cooling water flows evenly while steam leaves the chamber."""
    spans = [(a, b) for name, a, b in phases() if name in ("evacuation", "exhaust")]
    total = sum(b - a for a, b in spans)
    return [(a, b, d("exhaust_cooling_water_per_cycle") / total) for a, b in spans]


def minutes(windows):
    """Mean of a set of windows in each whole minute of the occupied time."""
    return [sum(f * max(0.0, min(b, m + 1) - max(a, m)) for a, b, f in windows)
            for m in range(int(OCCUPIED))]


STEAM = minutes(steam_windows())                                   # kg/h
PUMP = minutes(pump_windows())                                     # share of the minute
WATER = [d("vacuum_pump_fresh_water") * p + c for p, c in zip(PUMP, minutes(cooling_windows()))]   # L/min
POWER = [d("vacuum_pump_power") * p + (CONTROL_POWER if m >= LOAD else 0) for m, p in enumerate(PUMP)]   # kW


def fleet(one, starts, base=0.0, hot=(420, 1440), length=1920):
    """Demand of all loads in each minute after midnight."""
    out = [base if hot[0] <= i < hot[1] else 0.0 for i in range(length)]
    for s in starts:
        for i, x in enumerate(one):
            out[int(s) + i] += x
    return out


def moving_mean(series, width):
    return [sum(series[i:i + width]) / width for i in range(len(series) - width + 1)]


def hourly(series):
    return [sum(series[60 * h:60 * h + 60]) / 60 for h in range(len(series) // 60)]


def pair_peak(gap):
    """Highest one-minute steam flow of two loads that start `gap` min apart, without jackets."""
    return max(fleet(STEAM, [0, gap], hot=(0, 0), length=200))


def exact_pair_peak(gap):
    """The same from the windows themselves, not from one-minute means."""
    w = steam_windows()
    both = [f1 + f2 for a, b, f1 in w for a2, b2, f2 in w if max(a, a2 + gap) < min(b, b2 + gap) - 1e-9]
    return max(both + [max(f for _, _, f in w)])


def half_minutes(starts, base=0.0, hot=(420, 1440), length=1920):
    """Steam flow in each half minute after midnight. All admissions begin and end on a half
    minute when the starts do, so each value is the true flow at every instant of its interval:
    nothing is averaged. Means over 2 and 30 values are moving means over 1 and 15 min."""
    out = [base if hot[0] <= i / 2 < hot[1] else 0.0 for i in range(2 * length)]
    for s in starts:
        for a, b, flow in steam_windows():
            first, last = 2 * (s + a), 2 * (s + b)
            assert abs(first - round(first)) + abs(last - round(last)) < 1e-6
            for i in range(round(first), round(last)):
                out[i] += flow
    return out


def true_peaks(starts, machines):
    """Highest instant, minutes that it lasts in one go, highest moving 1-min and 15-min mean (kg/h)."""
    f = half_minutes(starts, JACKET * machines)
    top, run, longest = max(f), 0, 0
    for q in f:
        run = run + 1 if q > top - 1e-6 else 0
        longest = max(longest, run)
    return top, longest / 2, max(moving_mean(f, 2)), max(moving_mean(f, 30)), f


def shortage(series, capacity, step=1.0):
    """Largest steam shortage (kg) if the generators make at most `capacity` kg/h."""
    level = worst = 0.0
    for q in series:
        level = min(0.0, level + (capacity - q) * step / 60)
        worst = min(worst, level)
    return -worst
