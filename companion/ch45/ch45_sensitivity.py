"""Margins, elasticities, one-at-a-time bands, extremes and sampling, and the peak that depends on the schedule."""
import csv
import functools
import math
import pathlib
import random

import ch45_model as M
from bookdata import read, write_output
from ch45_verify import chain
from design_cycle import cycle_minutes
from design_fleet import simulate

d = functools.lru_cache(None)(lambda k: read("design", k))
DATA = M.HERE.parents[2] / "diagrams" / "data"

# input: (low, expected, high, does it act on Herat's demand band of the project?)
BANDS = {
    "units_per_case": (2.0, 2.5, 3.0), "elective_cases_per_room": (3.0, 4.0, 5.0),
    "workload_growth_rate": (0.01, 0.02, 0.03), "peak_day_factor": (1.15, 1.25, 1.35),
    "emergency_cases_per_day": (8.0, 10.0, 14.0), "load_steel_per_unit": (4.0, 6.0, 12.0),
    "final_rinse_per_unit": (6.0, 10.0, 15.0), "dialysis_stations": (18, 24, 30), "dialysis_shifts_design": (2, 3, 3),
    "load_fill_fraction": (0.75, 0.85, 0.95),
    "washer_soft_water_per_unit": (20.0, 25.0, 35.0), "vacuum_pump_fresh_water": (3.0, 5.0, 8.0),
    "raw_silica": (15.0, 22.0, 34.0), "raw_water_temperature_winter": (6.0, 10.0, 14.0), "hardness_factor": (0.7, 1.0, 1.3)}
OUT = ("units_design_day", "sterilizers_duty", "permeate_design_day", "raw_water_design_day", "electric_energy_design_day")


def varied(key, value):
    if key == "hardness_factor":
        return M.run(water=M.harder(value))
    return M.run(change={key: value})


def bands():
    base = M.run()
    rows = {}
    for key, (lo, mid, hi) in BANDS.items():
        a, b = (base if v == mid else varied(key, v) for v in (lo, hi))
        rows[key] = {o: (a[o], base[o], b[o]) for o in OUT}
    return rows


def units(c, e, s, g, p):
    """Units of the design day: rooms x cases + emergencies, wards 34 and others 20, growth, peak day, reserve."""
    return ((d("elective_rooms") * c + e) * s + d("units_wards_per_day") + d("other_units_per_day")) \
        * (1 + g) ** d("workload_growth_years") * p * (1 + d("emergency_reserve_fraction"))


FIVE = ("elective_cases_per_room", "emergency_cases_per_day", "units_per_case", "workload_growth_rate", "peak_day_factor")


def triangle_sd(a, m, b):
    return math.sqrt((a * a + m * m + b * b - a * m - a * b - m * b) / 18)


def elasticity(f, x, i, step=1e-4):
    """(dy/y)/(dx/x) by central difference."""
    up, dn = list(x), list(x)
    up[i] *= 1 + step
    dn[i] *= 1 - step
    return (f(*up) - f(*dn)) / f(*x) / (2 * step)


def first_order():
    mid = [BANDS[k][1] for k in FIVE]
    s = [elasticity(units, mid, i) for i in range(5)]
    r = [triangle_sd(*BANDS[k]) / BANDS[k][1] for k in FIVE]
    parts = [(a * b) ** 2 for a, b in zip(s, r)]
    return s, r, parts, math.sqrt(sum(parts))


# [start: sample]
def quantile_triangle(q, a, m, b):
    c = (m - a) / (b - a)
    return a + math.sqrt(q * (b - a) * (m - a)) if q < c else b - math.sqrt((1 - q) * (b - a) * (b - m))


def sample(n=40_000, seed=45, together=False):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        q = rng.random()
        out.append(units(*(quantile_triangle(q if together else rng.random(), *BANDS[k]) for k in FIVE)))
    return sorted(out)
# [end: sample]


def water_elasticities():
    """Elasticity of the raw water, from the chain of one line per step. Units change loads and make-up with them."""
    def f(u, dial, y, h, wc):
        n = d("cycles_design_day") * u
        m = d("makeup_water_design_day") / 1000 * (0.02 + 0.98 * u)     # chamber steam and most of the blowdown follow the units
        r = d("manual_rinse_water") + d("units_design_day") * u * d("final_rinse_per_unit") / 1000
        return chain(U=d("units_design_day") * u, N=n, M=m, R=r, D=d("dialysis_water_design_day") * dial,
                     Y=d("first_pass_recovery") * y, H=d("raw_hardness") * h, wc=d("soft_water_per_cycle") * wc)["raw"]
    names = ("units", "dialysis water", "recovery", "hardness", "water per cycle")
    return {k: elasticity(f, [1.0] * 5, i) for i, k in enumerate(names)}


# ---------------------------------------------------------------- the peak
def minutes(starts, one, jackets):
    flow = [0.0] * 1920
    for s in starts:
        for i, x in enumerate(one):
            flow[s + i] += x
    return [x + (jackets if 420 <= i < 1440 else 0) for i, x in enumerate(flow)]


def shortage(flow, supply):
    """Largest steam deficit (kg) of the day when the generators give `supply` kg/h."""
    level = worst = 0.0
    for q in flow:
        level = min(0.0, level + (supply - q) / 60)
        worst = min(worst, level)
    return -worst


def day(units_day, arrival, interval, one, n=4):
    starts, queue = simulate(units_day, arrival, n, int(d("sterilizer_occupied_time")), d("units_per_cycle"), interval,
                             d("sterilizer_day_start"), 480)
    flow = minutes(starts, one, d("jacket_steam_flow") * n)
    return dict(quarter=max(sum(flow[i:i + 15]) / 15 for i in range(1500)), minute=max(flow), loads=len(starts),
                short=shortage(flow, d("generators_duty") * d("generator_capacity") - d("steam_line_condensate")),
                end=(starts[-1] + 56) / 60, queue=queue, starts=starts, flow=flow)


def arrivals(rng, spread=0.2):
    """The day's arrival shares, every hour changed by up to +-20 percent, sum kept at 1."""
    a = [x * rng.uniform(1 - spread, 1 + spread) for x in d("arrival_profile")]
    return [x / sum(a) for x in a]


def peaks(interval, n=400, seed=45):
    rng, one = random.Random(seed), cycle_minutes(M.run())
    return [day(d("units_design_day"), arrivals(rng), interval, one) for _ in range(n)]


def worst_minute():
    """Bound by hand: one machine in its first pulse, another one heating, four jackets."""
    pulse = d("steam_pulse_masses")[0] / d("pulse_time") * 60
    heat = d("steam_heating_mass") / d("heating_time") * 60
    jackets = d("sterilizers_duty") * d("jacket_steam_flow")
    return pulse, heat, jackets, pulse + heat + jackets


def instant_peak(offset):
    """Highest flow (kg/h) of two cycles that start `offset` min apart, in half minutes; minute averages hide it."""
    one = [0.0] * 20
    for m in d("steam_pulse_masses"):
        one += [0.0] * 5 + [m / 1.5 * 60] * 3
    one += [d("steam_heating_mass") / 5 * 60] * 10
    n = round(2 * offset)
    a, b = one + [0.0] * n, [0.0] * n + one
    return max(x + y for x, y in zip(a, b)) + d("sterilizers_duty") * d("jacket_steam_flow")


def pick(rows, key, q):
    v = sorted(r[key] for r in rows)
    return v[min(len(v) - 1, int(q * len(v)))]


def pipe_velocity(flow, di):
    import steam
    return flow / 3600 * steam.saturated(p=d("generator_pressure")).vg / (math.pi / 4 * (di / 1000) ** 2)


def write_csv(name, header, rows):
    with open(DATA / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows([[f"{x:.6g}" if isinstance(x, float) else x for x in r] for r in rows])


def main():
    out = ["A  one input at a time; low / high result"]
    rows = bands()
    out += [f"   {k:29s}" + " ".join(f"{r[o][0]:7.1f}{r[o][2]:7.1f}" for o in OUT) for k, r in rows.items()]
    out += ["   columns: units, duty sterilizers, permeate, raw water, kWh",
            "   base " + " ".join(f"{rows['units_per_case'][o][1]:.2f}" for o in OUT)]
    s, r, parts, u = first_order()
    out += ["B  units of the design day: elasticity, relative u, share of variance"]
    out += [f"   {k:27s}{a:7.3f}{b:8.4f}{c / sum(parts):7.3f}" for k, a, b, c in zip(FIVE, s, r, parts)]
    out += [f"   relative standard uncertainty {u:.4f}"]
    corners = [units(*(BANDS[k][i] for k in FIVE)) for i in range(3)]
    free, tied = sample(), sample(together=True)
    out += ["C  low, expected, high: " + ", ".join(f"{x:.1f}" for x in corners)]
    cap4 = 4 * d("cycles_per_sterilizer_day") * d("units_per_cycle")
    for name, v in (("independent", free), ("together", tied)):
        n = len(v)
        qs = [v[int(q * n)] for q in (.05, .5, .9, .95)]
        above = [sum(x > c for x in v) / n for c in (cap4, cap4 * 5 / 4, 0.95 * corners[2])]
        out += [f"   {name:12s} p5 p50 p90 p95 " + " ".join(f"{q:.0f}" for q in qs) + f"  mean {sum(v) / n:.1f}"
                + f"  sd {math.sqrt(sum((x - sum(v) / n) ** 2 for x in v) / n):.1f}",
                f"      share above {cap4:.0f}: {above[0]:.3f}, above {cap4 * 5 / 4:.0f}: {above[1]:.4f}, near high: {above[2]:.5f}"]
    out += ["D  elasticity of the raw water: " + ", ".join(f"{k} {v:.2f}" for k, v in list(water_elasticities().items())[:3]),
            "   " + ", ".join(f"{k} {v:.2f}" for k, v in list(water_elasticities().items())[3:])]
    p = worst_minute()
    out += ["E  worst minute: " + " + ".join(f"{x:.2f}" for x in p[:3]) + f" = {p[3]:.2f} kg/h"]
    for di, dn in ((22.5, "DN20"), (27.9, "DN25")):
        out += [f"   {dn}: {pipe_velocity(d('steam_main_flow'), di):.1f} m/s at 148, {pipe_velocity(p[3], di):.1f} m/s at worst minute"]
    out += ["   half-minute peak for start intervals " + ", ".join(f"{t:g} min: {instant_peak(t):.0f}" for t in (10, 14, 14.5, 15))]
    one = cycle_minutes(M.run())
    for t in (10, 14, 15):
        b = day(d("units_design_day"), d("arrival_profile"), t, one)
        v = peaks(t)
        out += [f"F  interval {t}: project day quarter {b['quarter']:.1f} minute {b['minute']:.1f} end {b['end']:.2f} queue {b['queue']:.0f}"]
        out += ["   400 days: quarter " + " ".join(f"{pick(v, 'quarter', q):.1f}" for q in (0, .5, .95, 1))
                + "  minute " + " ".join(f"{pick(v, 'minute', q):.1f}" for q in (0, .5, 1)),
                "      shortage " + " ".join(f"{pick(v, 'short', q):.2f}" for q in (0, .5, 1))
                + f"  end {pick(v, 'end', .5):.2f} {pick(v, 'end', 1):.2f}"
                + f"  above 66.7: {sum(x['quarter'] > 66.7 for x in v) / len(v):.3f}"]
    for n in (3, 4, 5):
        b = day(d("units_design_day"), d("arrival_profile"), 10, one, n)
        out += [f"G  {n} machines: last load out {b['end']:.2f} h, longest queue {b['queue']:.0f} units"]
    write_csv("ch45-tornado.csv", ["key", "low", "high"],
              [[k.replace("_", "-"), r["raw_water_design_day"][0], r["raw_water_design_day"][2]] for k, r in rows.items()])
    for name, v in (("free", free), ("tied", tied)):
        h = [0] * 41
        for x in v:
            h[int((x - 210) // 10)] += 1
        write_csv(f"ch45-units-{name}.csv", ["u", "percent"], [[210 + 10 * i, 100 * c / len(v)] for i, c in enumerate(h)] + [[620, 0.0]])
    write_output(__file__, "b_sensitivity", M.fold(out))


if __name__ == "__main__":
    main()
