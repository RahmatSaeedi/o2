"""Chapter 32: the permeate tank while no train produces; three rules for stopping the washers.

    python companion/ch32/ch32_water.py

Balance solved every minute:  dV/dt = q_in - q_out  (demand of the design day, chapter 30).
"""
from __future__ import annotations

import csv
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402

D = lambda key: read("design", key)          # noqa: E731
USABLE = D("permeate_tank_volume") * D("tank_usable_fraction")
TRAIN = D("first_pass_permeate_flow")
LOSS = 1 + D("permeate_loss_fraction")
CONC = D("second_pass_permeate_flow") * (1 / D("second_pass_recovery") - 1)
RUN = D("second_pass_run_profile")
DIAL = [LOSS * (d + CONC * r) for d, r in zip(D("dialysis_hourly_profile"), RUN)]
RINSE = [LOSS * r for r in D("rinse_hourly_profile")]
STEAM = [LOSS * m for m in D("makeup_hourly_profile")]
STARTS = [int(h) for h in D("dialysis_shift_starts")]
TREATMENT = D("dialysis_treatment_time")
MARGIN = 0.4                                 # m3, chosen: uncertainty of the level and of the forecast
SHIFT_MARGIN = 0.2                           # m3, chosen: smaller, or the shift signal would flicker when the rule works perfectly


def total(profile, a, b):
    """Integral of an hourly profile from hour a to hour b."""
    s, h = 0.0, a
    while h < b - 1e-9:
        e = min(b, int(h + 1e-9) + 1)
        s += profile[int(h + 1e-9)] * (e - h)
        h = e
    return s


def committed(hour, shifts=STARTS):
    """Water that dialysis and the generators still need until the end of the last treatment, m3.
    Rinsing of the dialysis machines after it (20 to 21 h) is NOT in it: main() prints that part."""
    end = max(shifts) + TREATMENT
    return total(DIAL, hour, end) + total(STEAM, hour, end) if hour < end else 0.0


def level_at(hour):
    """Usable water on the design day with one train running, m3 (starts full at midnight)."""
    v = USABLE
    for m in range(int(round(hour * 60))):
        h = m // 60
        v = min(USABLE, v + (TRAIN - DIAL[h] - RINSE[h] - STEAM[h]) / 60)
    return v


# [start: outage]
def outage(trip, rule, repair=8.0, low=5.0):
    """No permeate from `trip` for `repair` hours. rule: 'none', 'level' (fixed level), 'forecast'."""
    v, rinse, rows, off, empty = level_at(trip), True, [], None, None
    for m in range(int(trip * 60), int((trip + repair) * 60)):
        h, t = (m // 60) % 24, m / 60
        if rinse and ((rule == "level" and v <= low) or (rule == "forecast" and v <= committed(t) + MARGIN)):
            rinse, off = False, t
        rows.append((t, max(v, 0.0), committed(t)))
        v -= (DIAL[h] + STEAM[h] + (RINSE[h] if rinse else 0.0)) / 60
        if v <= 0 and empty is None:
            empty = t
    return {"rows": rows, "off": off, "empty": empty, "left": v}
# [end: outage]


def clock(h):
    return "-" if h is None else f"{int(h):02d}:{int(round((h % 1) * 60)) % 60:02d}"


def main():
    end = max(STARTS) + TREATMENT
    v = level_at(13)
    out = [f"usable volume {USABLE:.2f} m3; one train {TRAIN:.2f} m3/h",
           f"draw 13 to 14 h: dialysis {DIAL[13]:.3f}, rinse {RINSE[13]:.3f}, generators {STEAM[13]:.3f}, "
           f"sum {DIAL[13] + RINSE[13] + STEAM[13]:.3f} m3/h",
           f"second-pass concentrate {CONC:.4f} m3/h",
           f"shares of the draw: dialysis {100 * DIAL[13] / (DIAL[13] + RINSE[13] + STEAM[13]):.0f}, rinse "
           f"{100 * RINSE[13] / (DIAL[13] + RINSE[13] + STEAM[13]):.0f}, generators "
           f"{100 * STEAM[13] / (DIAL[13] + RINSE[13] + STEAM[13]):.1f} percent",
           f"level at 13:00 {v:.3f} m3; lowest of a normal day {min(level_at(h) for h in range(1, 25)):.3f} m3",
           f"needed 13 to 20 h: dialysis {total(DIAL, 13, end):.3f}, generators {total(STEAM, 13, end):.3f}, "
           f"rinse {total(RINSE, 13, end):.3f} m3",
           f"committed at 13:00 {committed(13):.3f}, at 16:00 {committed(16):.3f} m3",
           f"one shift of 4 h: {total(DIAL, 16, 20):.3f} m3 dialysis, {total(STEAM, 16, 20):.3f} generators", "",
           "rule      | washers off | tank empty | left at 20:00 (m3)"]
    for rule in ("none", "level", "forecast"):
        r = outage(13, rule)
        left = next(x[1] for x in r["rows"] if x[0] >= end - 1e-9)
        out.append(f"{rule:9s} | {clock(r['off']):11s} | {clock(r['empty']):10s} | {left:.3f}")
        with open(os.path.join(ROOT, "diagrams", "data", f"ch32-tank-{rule}.csv"), "w", encoding="utf-8", newline="\n") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(("t", "v", "need"))
            w.writerows([[f"{a:.4f}" for a in x] for x in r["rows"][::3]])
    r = outage(13, "level", low=7.0)
    out.append(f"fixed level 7.0 m3 : off {clock(r['off'])}, empty {clock(r['empty'])}")
    out += ["", "trip at | empty without a rule | washers off (forecast) | empty | level"]
    for h in (6, 8, 10, 11, 12, 13, 14, 15, 16, 18):
        a, b = outage(h, "none", 14), outage(h, "forecast", 14)
        out.append(f"{h:02d}:00 | {clock(a['empty']):6s} | {clock(b['off']):6s} | {clock(b['empty']):6s} | {level_at(h):.2f}")
    t = 13.0                                 # hand formula: constant flows between 13:00 and the action
    act = (v - committed(13) - MARGIN) / RINSE[13]
    out.append(f"hand: action after (V - V_c - margin)/q_rinse = {act:.2f} h = {60 * act:.0f} min, at {clock(t + act)}")
    out += ["", "hour | dialysis | rinse | generators (m3/h)"]
    out += [f"{h:2d} | {DIAL[h]:.3f} | {RINSE[h]:.3f} | {STEAM[h]:.3f}" for h in range(12, 21)]
    out += ["", "fixed level m3 | trains stop at | washers off | tank empty | left at 20:00"]
    for low in (5.8, 5.9, 6.0, 6.5, 6.7):
        for trip in (13, 14):
            r = outage(trip, "level", 14, low)
            left = next(x[1] for x in r["rows"] if x[0] >= end - 1e-9)
            out.append(f"{low} | {trip}:00 | {clock(r['off'])} | {clock(r['empty'])} | {left:.2f}")
    for margin in (0.3, 0.5):
        out.append(f"margin {margin}: action after {60 * (v - committed(13) - margin) / RINSE[13]:.0f} min")
    after = DIAL[20] + STEAM[20]
    out.append(f"20 to 21 h: dialysis {DIAL[20]:.2f}, generators {STEAM[20]:.2f}, sum {after:.2f} m3; "
               f"13 to 21 h {total(DIAL, 13, 21) + total(STEAM, 13, 21):.2f} m3")
    low = RINSE[22]                         # last hour of the day: hand rinsing only
    out.append(f"sinks {low:.3f} m3/h, from 13:19 to 20:00 {low * (20 - 13 - 19 / 60):.2f} m3")
    out.append("normal morning, volume against committed + margin: "
               + ", ".join(f"{h}:00 {level_at(h):.2f}/{committed(h) + MARGIN:.2f}" for h in (8, 11, 12, 13)))
    write_output(__file__, "water", [w for s in out for w in (textwrap.wrap(s, 78) or [""])])


if __name__ == "__main__":
    main()
