"""Chapter 19: from the masses of one cycle to flows in time, for one and for several sterilizers.

    python companion/ch19/ch19_profile.py       (also writes the curves of the figures)
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ch19_cycle import D, cycle, jacket, publish, saturated, write_output          # noqa: E402

STEP = 0.1                                      # min
DATA = Path(__file__).resolve().parents[2] / "diagrams" / "data"


def timetable():
    """(name, minutes) from the start of loading; one sterilizer, one occupied time."""
    rows = [("loading", D("loading_time"))]
    for _ in range(D("vacuum_pulses")):
        rows += [("evacuation", D("evacuation_time")), ("pulse", D("pulse_time"))]
    return rows + [("heating", D("heating_time")), ("exposure", D("exposure_time")), ("exhaust", D("exhaust_time")),
                   ("drying", D("drying_time")), ("air", D("air_time"))]


def series(jacket_on=True):
    """Steam flow (kg/h) of one sterilizer in steps of STEP minutes, minute 0 = loading starts."""
    masses = [r["steam"] for r in cycle()["rows"]]
    out, k, base = [], 0, jacket()["flow"] if jacket_on else 0.0
    for name, minutes in timetable():
        flow = 0.0
        if name in ("pulse", "heating"):
            flow, k = masses[k] / minutes * 60, k + 1
        out += [flow + base] * round(minutes / STEP)
    return out


def together(offsets):
    """Sum of several equal sterilizers, each started `offset` minutes later (first shift counted from minute 0)."""
    one, base = series(False), jacket()["flow"]
    n = round(max(offsets) / STEP) + len(one)
    total = [base * len(offsets)] * n
    for o in offsets:
        for i, x in enumerate(one):
            total[i + round(o / STEP)] += x
    return total


def moving_mean(flow, minutes):
    w = round(minutes / STEP)
    run = sum(flow[:w])
    best = run
    for i in range(w, len(flow)):
        run += flow[i] - flow[i - w]
        best = max(best, run)
    return best / w


def steady(n, interval, cycles=12):
    """Highest moment and highest 15 min when n sterilizers start one after another without a pause."""
    occ = D("sterilizer_occupied_time")
    # each machine starts again when it is free, but never closer than `interval` to the start before
    starts, free, last = [], [0.0] * n, -1e9
    for _ in range(n * cycles):
        i = min(range(n), key=lambda j: free[j])
        t = max(free[i], last + interval)
        starts.append(t)
        free[i], last = t + occ, t
    flow = together(starts)
    base = jacket()["flow"]
    flow = [x - base * len(starts) + base * n for x in flow]
    return max(flow), moving_mean(flow, 15)


def fixed_valve_window(largest=141.43, end=128.4):
    """Minutes from the first pulse to the end of heating when the valve has one opening: (least, most)."""
    m = [r["steam"] for r in cycle()["rows"]]
    pulses = sum(m[:3]) / largest * 60 + (D("vacuum_pulses") - 1) * D("evacuation_time")
    return pulses + m[3] / largest * 60, pulses + m[3] / end * 60


def utilities():
    """Water, power and drain of one cycle."""
    c = cycle()
    keep, cw = D("retained_condensate_fraction"), 4.186
    run = D("vacuum_pulses") * D("evacuation_time") + D("exhaust_time") + D("drying_time")
    seal = D("vacuum_pump_fresh_water") * run
    vapour = c["fill"] + keep * c["cond"]
    liquid = (1 - keep) * c["cond"]
    s = saturated(p=D("pulse_high_pressure"))
    limit, cold = D("drain_temperature_limit"), D("raw_water_temperature_summer")
    heat_v, heat_l = vapour * (s.hg - cw * limit), liquid * (s.hf - cw * limit)
    cool = (heat_v + heat_l) / (cw * (limit - cold))
    pump, ctrl = D("vacuum_pump_power") * run / 60, 0.5 * D("cycle_time") / 60
    return dict(run=run, seal=seal, vapour=vapour, liquid=liquid, heat_v=heat_v, heat_l=heat_l, cool=cool,
                water=seal + cool, pump=pump, control=ctrl, energy=pump + ctrl, drain=seal + cool + vapour + liquid)


def by_phase():
    """Per phase: name, minutes, soft water, drain (L/min), power (kW). What would leave after pulse 3 leaves in the exhaust."""
    rows, keep, cw = cycle()["rows"], D("retained_condensate_fraction"), 4.186
    limit, cold = D("drain_temperature_limit"), D("raw_water_temperature_summer")
    s = saturated(p=D("pulse_high_pressure"))
    water_v = (s.hg - cw * limit) / (cw * (limit - cold))          # L of cooling water per kg of vapour
    water_l = (s.hf - cw * limit) / (cw * (limit - cold))
    waiting, out, k = 0.0, [], 0
    for name, minutes in timetable():
        cool = gone = 0.0
        if name in ("pulse", "heating"):
            r, k = rows[k], k + 1
            gone = (1 - keep) * r["cond"]
            cool = gone * water_l
            waiting += r["fill"] + keep * r["cond"]
        elif name in ("evacuation", "exhaust"):
            gone, waiting = waiting, 0.0
            cool = gone * water_v
        pump = name in ("evacuation", "exhaust", "drying")
        soft = cool / minutes + D("vacuum_pump_fresh_water") * pump
        out.append((name, minutes, soft, soft + gone / minutes,
                    D("vacuum_pump_power") * pump + 0.5 * (name != "loading")))
    return out


def curves():
    """CSV files for the figures: pressure and saturation temperature, steam flow, two machines."""
    patm, low, high, pexp = D("atmospheric_pressure"), D("pulse_low_pressure"), D("pulse_high_pressure"), cycle()["p_exp"]
    t, p, rows = 0.0, patm, []
    for name, minutes in timetable()[1:]:
        end = dict(evacuation=low, pulse=high, heating=pexp, exposure=pexp, exhaust=low, drying=low, air=patm)[name]
        for i in range(21):
            f = i / 20
            q = p * (end / p) ** f if name in ("evacuation", "exhaust") else p + (end - p) * f
            rows.append((t + minutes * f, q))
        t, p = t + minutes, end
    os.makedirs(DATA, exist_ok=True)
    with open(DATA / "ch19-pressure.csv", "w", newline="\n") as fh:
        fh.write("t,p\n" + "".join(f"{a:.3f},{b:.2f}\n" for a, b in rows))
    load = cycle()["rows"]
    ends = [4, 8, 12, 17]
    pts = [(0, D("room_temperature")), (2.5, D("room_temperature"))]
    for e, r in zip(ends, load):
        pts.append((e, r["t_load"]))
        if "drop" in r and e < 12:
            pts.append((e + 2.5, r["t_load"] - r["drop"]))
    pts.append((21, 134))
    with open(DATA / "ch19-load.csv", "w", newline="\n") as fh:
        fh.write("t,T\n" + "".join(f"{a:.2f},{b:.2f}\n" for a, b in pts))

    def steps(flow, name):
        out, last = ["t,q"], None
        for i, x in enumerate(flow):
            if last is None or abs(x - last) > 1e-9:
                if last is not None:
                    out.append(f"{i * STEP:.2f},{last:.2f}")
                out.append(f"{i * STEP:.2f},{x:.2f}")
                last = x
        out.append(f"{len(flow) * STEP:.2f},{last:.2f}")
        (DATA / name).write_text("\n".join(out) + "\n", newline="\n")
    from ch19_checks import ratio
    with open(DATA / "ch19-dry.csv", "w", newline="\n") as fh:
        fh.write("p,r\n" + "".join(f"{q / 2},{ratio(q / 2):.4f}\n" for q in range(4, 81)))
    steps(series(), "ch19-flow.csv")
    steps(together([0, 10]), "ch19-two-10.csv")
    steps(together([0, 15]), "ch19-two-15.csv")
    for col, name in ((2, "water"), (3, "drain"), (4, "power")):
        steps([r[col] for r in by_phase() for _ in range(round(r[1] / STEP))], f"ch19-{name}.csv")
    with open(DATA / "ch19-offset.csv", "w", newline="\n") as fh:
        fh.write("d,q\n")
        for i in range(0, 181):
            fh.write(f"{i / 10:.1f},{max(together([0, i / 10])):.2f}\n")


def main():
    c, j, occ = cycle(), jacket(), D("sterilizer_occupied_time")
    total = c["steam"] + j["flow"] * occ / 60
    mean = total / occ * 60
    one = series()
    lines = ["ONE STERILIZER"]
    for r, m in zip(c["rows"], [1.5, 1.5, 1.5, 5]):
        lines.append(f"  {r['steam']:.4f} kg in {m} min: {r['steam'] / m * 60:.2f} kg/h, with jacket {r['steam'] / m * 60 + j['flow']:.2f}")
    active = 3 * D("pulse_time") + D("heating_time")
    lines += [f"mean {mean:.3f} kg/h; peak {max(one):.2f} kg/h; ratio {max(one) / mean:.2f}",
              f"chamber takes steam in {active:.1f} of {occ:.0f} min ({100 * active / occ:.0f} %)",
              f"check by adding the profile: {sum(one) * STEP / 60:.4f} kg",
              "highest mean over 1, 2, 5, 10, 15, 30 min: " + " ".join(f"{moving_mean(one, w):.1f}" for w in (1, 2, 5, 10, 15, 30))]
    u = utilities()
    lines += ["", "OTHER UTILITIES OF ONE CYCLE"]
    lines += [f"  {k:8s} {v:9.3f}" for k, v in u.items()]
    lines += ["", "BY PHASE: min, soft water L/min, drain L/min, power kW"]
    lines += [f"  {a:11s} {b:5.1f} {w:7.2f} {d:7.2f} {p:5.1f}" for a, b, w, d, p in by_phase()]
    bp = by_phase()
    lines.append(f"  sums: water {sum(r[1] * r[2] for r in bp):.2f} L, drain {sum(r[1] * r[3] for r in bp):.2f} L,"
                 f" energy {sum(r[1] * r[4] for r in bp) / 60:.3f} kWh")
    lines += ["", "TWO STERILIZERS: start difference min, highest moment kg/h, highest 15 min"]
    for d in (0, 1, 2, 4, 5, 8, 10, 12, 14, 14.5, 15, 20):
        f = together([0, d])
        lines.append(f"  {d:5.1f} {max(f):7.1f} {moving_mean(f, 15):6.1f}")
    lines += ["", "FOUR STERILIZERS WITHOUT PAUSE: least interval, highest moment, highest 15 min"]
    for d in (0, 5, 10, 12, 14, 14.5, 15):
        a, b = steady(4, d)
        lines.append(f"  {d:5.1f} {a:7.1f} {b:6.1f}")
    base = j["flow"]
    two = [x + 2 * base for x in together([0, 14])]
    lines.append(f"four at work, 14 min: highest moving minute {moving_mean(two, 1):.1f} kg/h")
    a, b = fixed_valve_window()
    lines.append(f"one valve opening: window {a:.2f}-{b:.2f} min; two admissions {2 * 141.43 + 2 * base:.1f} kg/h")
    lines.append(f"two starts 4 min apart: first pulse on second pulse {141.43 + 77.96 + 2 * base:.1f} kg/h")
    f = together([0, 10, 20, 30])
    lines.append(f"four starts exactly 10 min apart: {max(f):.1f} and {moving_mean(f, 15):.1f} kg/h")
    write_output(__file__, "c_profile", lines)
    curves()
    src = dict(tag="computed", source="companion/ch19/ch19_profile.py", retrieved="2026-12-25")
    publish("ch19", {
        "two_sterilizer_peak_10min": dict(value=round(max(together([0, 10])), 2), unit="kg/h", **src,
            note="highest flow of two sterilizers whose starts are exactly 10 min apart, jackets included"),
        "start_interval_without_overlap": dict(value=14.5, unit="min", **src,
            note="smallest start difference at which no steam admission of two equal cycles overlaps, when larger than 0"),
        "steam_per_cycle_chamber_from_pulse_pressure": dict(value=round(cycle(last_from="high")["steam"], 3), unit="kg", **src,
            note="chamber steam if heating starts from the pulse pressure and not from the evacuated pressure"),
        "drain_water_per_cycle": dict(value=round(u["drain"], 1), unit="L", **src,
            note="seal water, cooling water and condensed steam of one cycle, jacket condensate not counted")})


if __name__ == "__main__":
    main()
