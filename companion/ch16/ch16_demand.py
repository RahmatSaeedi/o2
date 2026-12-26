"""Chapter 16: the water demand of the dialysis unit of the running project, in a day
and hour by hour.

    python companion/ch16/ch16_demand.py

The numbers of the project are owned by this chapter and stand in companion/design/
(design_workload.dialysis). This program derives them again from the same printed
inputs, by its own route, and prints the difference. The inputs are teaching
assumptions: no real unit was surveyed, and nothing here is a treatment prescription.
"""
from __future__ import annotations

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402
from ch16_exposure import water_of_one_treatment  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")

STATIONS = dict(low=18, expected=24, high=30)
SHIFTS_DESIGN = dict(low=2, expected=3, high=3)
SHIFTS_TODAY = 2
SHIFT_STARTS = (6, 11, 16)        # hour at which each shift begins
TREATMENT_HOURS = 4


def day_water(stations, shifts, per_treatment):
    """Cubic metres of a day: treatments x water of one treatment."""
    return stations * shifts * per_treatment / 1000.0


def hourly_profile(stations, shifts, flow_l_min, rinse_l):
    """m3/h drawn by the stations in each hour 0..23.

    While a shift runs, every station draws the dialysate flow. In the hour after a
    shift, every machine is rinsed and disinfected once.
    """
    out = [0.0] * 24
    draw = stations * flow_l_min * 60.0 / 1000.0
    for start in SHIFT_STARTS[:shifts]:
        for k in range(TREATMENT_HOURS):
            out[start + k] += draw
        out[start + TREATMENT_HOURS] += stations * rinse_l / 1000.0
    return out


def main():
    lines, say = [], None
    lines.append("A. water of one treatment")
    say = lines.append
    flow, rinse = 0.5, 20.0
    dialysate, per_treatment = water_of_one_treatment(flow, 4.0, rinse)
    say(f"  dialysate  {dialysate:6.1f} L   rinse {rinse:5.1f} L   together {per_treatment:6.1f} L")

    say("")
    say("B. the day of the unit")
    say("  case        stations  shifts  treatments   water m3/d")
    rows = []
    for case in ("low", "expected", "high"):
        n, s = STATIONS[case], SHIFTS_DESIGN[case]
        v = day_water(n, s, per_treatment)
        say(f"  {case:10s} {n:8d} {s:7d} {n * s:11d} {v:12.2f}")
        rows.append([case, n, s, n * s, round(v, 3)])
    today = day_water(STATIONS["expected"], SHIFTS_TODAY, per_treatment)
    say(f"  at opening, two shifts, 24 stations:            {today:12.2f}")

    say("")
    say("C. hour by hour, design day (24 stations, 3 shifts)")
    prof = hourly_profile(STATIONS["expected"], SHIFTS_DESIGN["expected"], flow, rinse)
    for first in (6, 14):
        hours = range(first, min(first + 8, 22))
        say("  hour " + " ".join(f"{h:5d}" for h in hours))
        say("  m3/h " + " ".join(f"{prof[h]:5.2f}" for h in hours))
    say(f"  sum of the hours {sum(prof):6.2f} m3/d   largest hour {max(prof):5.2f} m3/h")
    with open(os.path.join(DATA, "ch16-profile.csv"), "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["hour", "m3_per_h"])
        w.writerows([[h, round(prof[h], 4)] for h in range(24)])

    say("")
    say("D. the same numbers from companion/design/, and the difference")
    say("  key                              this program    design   difference")
    mine = {"dialysate_per_treatment": dialysate,
            "dialysis_water_per_treatment": per_treatment,
            "dialysis_treatments_design_day": STATIONS["expected"] * SHIFTS_DESIGN["expected"],
            "dialysis_water_design_day": sum(prof),
            "dialysis_water_today": today,
            "dialysis_station_flow_total": STATIONS["expected"] * flow * 60 / 1000.0,
            "dialysis_water_design_day_low": day_water(STATIONS["low"], SHIFTS_DESIGN["low"], per_treatment),
            "dialysis_water_design_day_high": day_water(STATIONS["high"], SHIFTS_DESIGN["high"], per_treatment)}
    for key, value in mine.items():
        theirs = read("design", key)
        say(f"  {key[:30]:30s} {value:9.3f} {theirs:9.3f}"
            f" {100 * (value - theirs) / theirs:+7.3f} %")

    say("")
    say("E. share of the plant")
    permeate = read("design", "permeate_design_day")
    say(f"  permeate of the design day     {permeate:7.2f} m3/d")
    say(f"  drawn by dialysis              {sum(prof):7.2f} m3/d"
        f"   = {100 * sum(prof) / permeate:4.1f} % of it")
    # the second pass works for dialysis alone, so its concentrate belongs to dialysis
    losses = 1 + read("design", "permeate_loss_fraction")
    with_second = (sum(prof) + read("design", "second_pass_concentrate_design_day")) * losses
    say(f"  with the second-pass concentrate{with_second:7.2f} m3/d"
        f"   = {100 * with_second / permeate:4.1f} % of it")
    r_permeate = read("revised_water", "permeate_design_day")
    r_second = (sum(prof) + read("revised_water", "second_pass_concentrate_design_day")) * losses
    say("  revised: the second pass runs all night (chapter 31),")
    say("  and the steam generators need more make-up")
    say(f"    permeate {r_permeate:6.2f} m3/d, dialysis with concentrate {r_second:6.2f} m3/d"
        f" = {100 * r_second / r_permeate:4.1f} %")
    makeup = read("design", "makeup_water_design_day") / 1000.0
    say(f"  steam make-up of the same day   {makeup:7.3f} m3/d"
        f"   = 1/{sum(prof) / makeup:4.1f} of the dialysis draw")
    write_output(__file__, "b_demand", lines)


if __name__ == "__main__":
    main()
