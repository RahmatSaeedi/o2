"""Chapter 15: numbers of the worked examples and the exercises.

    python companion/ch15/ch15_exercises.py
"""
from __future__ import annotations

import math

import ch15_workload as wl
from bookdata import constant, read, write_output

SMALL = dict(hospital_beds=200, bed_occupancy=0.80, elective_rooms=4, elective_cases_per_room=3,
             emergency_cases_per_day=3, units_per_case=2.2, ward_units_per_occupied_bed=0.05, other_units_per_day=6,
             workload_growth_rate=0.03, workload_growth_years=8, peak_day_factor=1.30, emergency_reserve_fraction=0.15)


def groups(shares, means, sds):
    """Mean, variance inside the groups and variance between them."""
    m = sum(p * x for p, x in zip(shares, means))
    inside = sum(p * s * s for p, s in zip(shares, sds))
    return m, inside, sum(p * (x - m) ** 2 for p, x in zip(shares, means))


def by_volume_or_mass(volume_l, mass_kg, unit_l=54.0, unit_kg=15.0):
    """Units counted for one operation; 15 kg is an invented limit."""
    return max(volume_l / unit_l, mass_kg / unit_kg)


def main():
    q, cap = read("design", "units_per_cycle"), read("design", "cycles_per_sterilizer_day")
    x, w = wl.inputs(), wl.workload(wl.inputs())
    s = wl.workload(SMALL)
    lines = ["Small hospital: " + " ".join(f"{k} {v:.4g}" for k, v in list(s.items())[:4]),
             "  " + " ".join(f"{k} {v:.4g}" for k, v in list(s.items())[4:])]
    n = math.ceil(s["design"] / q)
    lines.append(f"  loads {n}, sterilizers {n / cap:.3f}")
    rate = q * 60 / read("design", "sterilizer_occupied_time")
    queue = 4 * (0.10 * s["design"] - rate)
    lines.append(f"  one machine {rate:.3f}/h, arrival {0.1 * s['design']:.3f}/h, queue {queue:.2f}, wait {queue / rate:.2f} h")
    m, a, b = groups((.7, .3), (1.5, 4.8), (.5, 1.8))
    lines.append(f"Groups: mean {m:.3f} inside {a:.3f} between {b:.3f} sd {math.sqrt(a + b):.3f}")
    lines.append(f"  count without groups {wl.operations_to_count(.25, math.sqrt(a + b)):.1f}, with {wl.operations_to_count(.25, math.sqrt(a)):.1f}")
    lines += ["", f"1 full wards: {wl.workload({**x, 'bed_occupancy': 1.0})['today']:.1f}",
              f"2 design day / yearly mean: {w['design'] / (w['today'] * 350 / 365):.3f}",
              f"3 doubling at 2 %: {math.log(2) / math.log(1.02):.2f} a"]
    d = wl.day_spread()
    lines.append(f"4 all operations alike: sd {math.sqrt(d['number'] + d['rest']):.2f} of {d['sd']:.2f}")
    r5 = 5 * rate
    lines.append(f"5 five machines {r5:.2f}/h, peak {w['design'] * .1:.2f}/h, queue {3 * (w['design'] * .1 - r5):.2f}")
    v = 400 * constant("planning_chamber_volume_per_case") + 800 * constant("planning_chamber_volume_per_bed_week")
    lines.append(f"7 volume {v:.1f} m3 a week, half-full 0.6 m3 chambers {v / .3:.1f}")
    loads = math.ceil(w["design"] / 8)
    per = 15 * 60 * read("design", "sterilizer_time_efficiency") / 40
    lines.append(f"8 claim: {loads} loads, {per:.2f} a day each, {loads / per:.2f} machines; with 56 min {loads / cap:.2f}")
    k = wl.peak_check(1.05)
    lines.append(f"9 season 5 %: first {k['first']:.1f}, z {k['z1']:.3f}, p {k['p1']:.3f}, days {k['days']:.1f}")
    reserve = w["design"] - w["peak"]
    lines.append(f"10 reserve {reserve:.2f} units, need 60, cancel {(60 - reserve) / x['units_per_case']:.1f} operations")
    few = wl.workload({**x, "units_per_case": 1.2})["design"]
    lines.append(f"Only units per operation 1.2: {few:.1f} units, loads and machines {wl.loads(few, 0.85)}")
    lines.append(f"Box of 27 L and 12 kg: {by_volume_or_mass(27, 12):.2f} units")
    write_output(__file__, "b_exercises", lines)


if __name__ == "__main__":
    main()
