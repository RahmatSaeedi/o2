"""Revised values for steam, sterilizer cycle, fleet, generators and energy.

companion/design is the first design and keeps its values. The chapters showed that some of them
are too weak or were counted for another question. This program calculates the revised values
from the first design, the steam tables and the published values of the chapters, and publishes
them under "revised_steam". Pressures are kPa absolute unless the name says gauge.

    python companion/revised_steam/revised_steam.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
COMP = os.path.dirname(HERE)
for _p in ("ch11", "ch20", "ch23", "ch25", ""):
    sys.path.insert(0, os.path.join(COMP, _p))

import ch11_mixture as mix                                          # noqa: E402
import ch11_pack as pack                                            # noqa: E402
import ch20_options as options                                      # noqa: E402
import ch20_schedule as sched                                       # noqa: E402
import ch23_generator as gen                                        # noqa: E402
import ch25_day as line                                             # noqa: E402
import ch25_steam_line as pipe                                      # noqa: E402
import steam                                                        # noqa: E402
from bookdata import publish, read, write_output                    # noqa: E402

D = lambda key: read("design", key)                                 # noqa: E731
DATE = "2026-12-25"

# ---- decisions (chosen, not calculated) ------------------------------------------------------
EVACUATIONS = 4                  # evacuations of the chamber; steam pulses between them = 3
EXPOSURE_PHASE = 4.25            # min: 4 min to be proved + 15 s equilibration (chapter 22)
SET_POINT = 135.5                # C (chapter 22); 134 C stays the lower limit
START_INTERVAL = 14.0            # min between two starts (chapter 20)
SUPPLY = 360.0                   # kPa absolute after the reducing valve (chapter 25)
MAIN = BRANCH = "DN25"           # steam main and branches (chapter 25)
RELIEF_SET_GAUGE = 300.0         # kPa: never above the design pressure of jacket and chamber
RELIEF_CD = 0.65                 # discharge coefficient, assumed until a certified valve is chosen
REDUCING_BORE, REDUCING_CD = 9.5, 0.80          # mm and - (chapter 25)
VALVE_CD = 0.80                  # inlet valve, assumed like the reducing valve
CLOSED_AGAIN = 280.0             # kPa gauge: the relief valve must be closed at this pressure (normal in Kabul 278)
HEATING = {n: n * 40 - 4.53 - 5 * D("jacket_steam_flow") for n in (2, 3)}    # kg/h left for warming
GENERATOR_LIMIT = 300.0          # mg/L in the generator water (chapter 24)
PUMP_FLOW = 80.0                 # m3/h nominal (chapter 21)
HOT_DOORS = 118.0                # C at the next start in continuous work (chapter 19)
MACHINES, PLACES = 5, 7
MAINTENANCE_DAYS, WORK_DAYS = 8, 350            # chapters 42 and 44
FILLINGS = (0.85, 0.68, 0.59, 0.50)
STANDING_LOSS_THREE, STANDING_COUNTED = 59.1, 16.2          # kWh/d, printed by chapter 23


# ---- the cycle ---------------------------------------------------------------------------------
# [start: timeline]
def timeline(evacuations=EVACUATIONS, exposure=EXPOSURE_PHASE):
    """[(name, first, last)] in minutes after loading begins. After the last evacuation
    the final heating follows at once, from the low pressure."""
    steps = [("loading", D("loading_time"))]
    for k in range(evacuations):
        steps.append(("evacuation", D("evacuation_time")))
        if k < evacuations - 1:
            steps.append(("pulse", D("pulse_time")))
    steps += [("heating", D("heating_time")), ("exposure", exposure), ("exhaust", D("exhaust_time")),
              ("drying", D("drying_time")), ("air", D("air_time"))]
    out, t = [], 0.0
    for name, long in steps:
        out.append((name, t, t + long))
        t += long
    return out
# [end: timeline]


OCCUPIED = timeline()[-1][2]
CYCLE = OCCUPIED - D("loading_time")


def masses(temperature=None, supply=None, doors=None, pulses=EVACUATIONS - 1, last_from_low=True):
    """Steam (kg) of each admission: energy balance of the open chamber, as in chapter 19."""
    p_top = steam.p_sat(temperature) if temperature else D("exposure_pressure")
    h_in = steam.wet(supply or D("sterilizer_supply_pressure"), D("supply_dryness")).h
    v, cl, cd = D("chamber_volume"), D("load_heat_capacity"), D("door_heat_capacity")
    tl, td = D("room_temperature"), doors or D("door_start_temperature")
    low, high = D("pulse_low_pressure"), D("pulse_high_pressure")
    rows = [(low, high, D("pulse_approach_fraction"))] * pulses
    if last_from_low:
        rows.append((low, p_top, 1.0))
    else:                                           # heating straight after the last pulse
        rows.append((high, p_top, 1.0))
    out = []
    for i, (p1, p2, share) in enumerate(rows):
        a, b = steam.saturated(p=p1), steam.saturated(p=p2)
        rise_door = share * max(0.0, b.t - td)          # a door hotter than the steam takes no heat and gives none back
        heat = cl * share * (b.t - tl) + cd * rise_door
        fill = v / b.vg - v / a.vg
        inner = v / b.vg * (b.hg - p2 * b.vg) - v / a.vg * (a.hg - p1 * a.vg)
        cond = (inner + heat - fill * h_in) / (h_in - b.hf)
        out.append(fill + cond)
        boils = i + 1 < len(rows) and rows[i + 1][0] < p2     # only an evacuation boils the kept water
        fall = D("retained_condensate_fraction") * cond * b.hfg / (cl + cd) if boils else 0.0
        tl, td = tl + share * (b.t - tl) - fall, td + rise_door - fall
    return out


def admissions(m, evacuations=EVACUATIONS):
    """[(first, last, kg/h)] of the steam admissions of one cycle."""
    spans = [(a, b) for name, a, b in timeline(evacuations) if name in ("pulse", "heating")]
    return [(a, b, 60 * x / (b - a)) for x, (a, b) in zip(m, spans)]


def pack_check(evacuations, pulse_high=None, gas=0.0, warm=False):
    """Chapter 11's pack in the chamber of the project: air fraction at its centre after 15 s."""
    low, p_e, v = D("pulse_low_pressure"), D("exposure_pressure"), D("chamber_volume")
    y = mix.air_after_pulses(evacuations, low, pulse_high or D("pulse_high_pressure"), p_e)
    steam_volume = pack.condensate(pack.M, pack.CP, pack.T0) * pack.S.vg
    sink = steam_volume / (pack.EPS * pack.V_PACK) / pack.T_RAMP
    diff = mix.diffusivity(134.0, p_e) / pack.TAU
    air = pack.captured(y, steam_volume, v) + mix.gas_in_steam(gas)[0] * steam_volume
    return pack.centre_fraction(air, sink, diff, pack.EPS, pack.T_EQ)


def pack_cases():
    """Four evacuations, heating in 240 s unless named: centre of the pack by the two models of chapter 11.
    (constant pressure, the same with steam gas at its limit, five evacuations with gas, rising pressure low and high)."""
    y = {n: mix.air_after_pulses(n, D("pulse_low_pressure"), D("pulse_high_pressure"), D("exposure_pressure")) for n in (4, 5)}
    v, out = D("chamber_volume"), {}
    for name, tau, ramp, mass in (("base", pack.TAU, 240.0, pack.M), ("tortuosity 2", 2.0, 240.0, pack.M),
                                  ("heating in 120 s", pack.TAU, 120.0, pack.M), ("1.3 x mass", pack.TAU, 240.0, 1.3 * pack.M),
                                  ("tortuosity 2 and 120 s", 2.0, 120.0, pack.M)):
        eps = 1 - mass / pack.V_PACK / pack.constant("density_cotton_fibre")
        vb = pack.condensate(mass, pack.CP, pack.T0) * pack.S.vg
        s, d = vb / (eps * pack.V_PACK) / ramp, mix.diffusivity(134.0, D("exposure_pressure")) / tau
        gas = mix.gas_in_steam(3.5)[0] * vb
        one = [pack.centre_fraction(pack.captured(y[n], vb, v) + g, s, d, eps, pack.T_EQ) for n, g in ((4, 0), (4, gas), (5, gas))]
        for mode in "PT":
            P, dt = pack.ramp_pressure(mode, ramp)
            one.append(pack.heat_with_rising_pressure(P, dt, [steam.t_sat(q) for q in P], y[4], tau, mass, V=v)[3])
        out[name] = one
    return out


PACK_LIMIT = mix.air_for_depression(D("exposure_pressure"), pack.constant("test_pack_temperature_limit"))


# ---- the fleet -----------------------------------------------------------------------------------
def whole_loads(machines, occupied=OCCUPIED):
    return math.floor(machines * sched.machine_capacity(sched.HOURS, sched.EFFICIENCY, occupied) + 1e-9)


def day(machines, occupied=OCCUPIED, interval=START_INTERVAL):
    ready = sched.ready_times(sched.UNITS, sched.PER_LOAD, sched.PROFILE)
    starts = sched.schedule(ready, machines, occupied, interval, sched.FIRST, grid=True)
    starts = [math.ceil(s - 1e-9) for s in starts]
    return starts, sched.largest_queue(starts, sched.UNITS, sched.PROFILE, sched.PER_LOAD)[0]


def years(machines):
    today = D("units_per_day") * D("peak_day_factor") * (1 + D("emergency_reserve_fraction"))
    return math.log(whole_loads(machines) * sched.PER_LOAD / today) / math.log(1 + D("workload_growth_rate"))


def least_filling(machines):
    return D("units_design_day") / (D("chamber_units") * whole_loads(machines))


def random_days(machines):
    """Chapter 20's 2000 random days with delays (mean delay from the time efficiency), new cycle."""
    delay = OCCUPIED * (1 / sched.EFFICIENCY - 1)
    old = sched.OCCUPIED
    sched.OCCUPIED = OCCUPIED                          # chapter 20 reads it at every load
    try:
        options.random_days.cache_clear()
        return options.random_days(machines, delay, 0, interval=START_INTERVAL)
    finally:
        sched.OCCUPIED = old
        options.random_days.cache_clear()


def group(needed, installed):
    """Chance that `needed` of `installed` machines work. As in chapter 20: planned work is never
    done on two machines at once; repairs are independent."""
    a = D("sterilizer_mtbf") / (D("sterilizer_mtbf") + D("sterilizer_mttr"))
    planned = installed * MAINTENANCE_DAYS / WORK_DAYS
    return (1 - planned) * at_least(needed, installed, a) + planned * at_least(needed, installed - 1, a)


def at_least(k, n, a):
    return sum(math.comb(n, j) * a ** j * (1 - a) ** (n - j) for j in range(k, n + 1))


# ---- steam in time ------------------------------------------------------------------------------
def flow_day(starts, m, machines, evacuations=EVACUATIONS):
    """Steam to all sterilizers (kg/h) in every half minute of a day, jackets included."""
    first = int(D("sterilizer_day_start") * 120)
    q = [0.0] * first + [machines * D("jacket_steam_flow")] * (2880 - first)
    for s in starts:
        for a, b, f in admissions(m, evacuations):
            for i in range(round(2 * (s + a)), round(2 * (s + b))):
                if i < 2880:
                    q[i] += f
    return q


def overlap(gap, m):
    """(peak of two machines without jackets kg/h, minutes in which two admissions run together)."""
    w, top, together = admissions(m), 0.0, 0.0
    for a, b, f in w:
        for c, e, g in w:
            t = min(b, e + gap) - max(a, c + gap)
            if t > 1e-9:
                top, together = max(top, f + g), together + t
    return max(top, max(f for *_, f in w)), together


def bad_band(m):
    """Limits (min, both excluded) of the start gaps round 14 min for which the first pulse meets a heating."""
    bad = [g / 2 for g in range(0, 80) if overlap(g / 2, m)[0] > 1.2 * max(f for *_, f in admissions(m))]
    low = high = START_INTERVAL
    while low - 0.5 in bad:
        low -= 0.5
    while high + 0.5 in bad:
        high += 0.5
    return low - 0.5, high + 0.5


def mean_15(flow):
    return max(sum(flow[i:i + 30]) / 30 for i in range(len(flow) - 30))


def needed_before_valve(flow, supply):
    """kPa before a fully open reducing valve that must pass `flow` kg/h."""
    lo, hi = supply, 900.0
    for _ in range(50):
        p = (lo + hi) / 2
        lo, hi = (p, hi) if nozzle_flow(math.pi / 4 * REDUCING_BORE ** 2, REDUCING_CD, p, supply) < flow else (lo, p)
    return hi


def morning(machines):
    """kg after a night for `machines` machines; chapter 23 publishes the sum for four, pipes included."""
    pipes = D("steam_main_warm_up_condensate") + 5 * D("steam_branch_warm_up_condensate")
    return machines * (read("ch23", "morning_steam_after_night") - pipes) / 4 + pipes


def after_days_off(machines):
    """The same after days off: the metal warmed is 17.3 kg a machine instead of 4.6 (both printed by chapter 23)."""
    return morning(machines) + machines * (17.3 - 4.6)


def free_gap(m):
    """Smallest start gap (half minutes) above which no two admissions meet."""
    return max(g / 2 for g in range(0, 80) if overlap(g / 2, m)[1] > 0) + 0.5


def runs(flow, level):
    best = now = 0
    for q in flow:
        now = now + 1 if q > level else 0
        best = max(best, now)
    return best / 2


def queue(interval, machines):
    """Starts of two rounds with a full waiting room."""
    free, last, out = [600.0] * machines, -1e9, []
    for _ in range(2 * machines):
        k = free.index(min(free))
        s = math.ceil(max(free[k], last + interval))
        out.append(s)
        last, free[k] = s, s + OCCUPIED
    return out


def worst_pipe(flow, on_line, main=MAIN, branch=BRANCH):
    """(lowest pressure before the farthest reducing valve, flow, generator pressure, end velocity)."""
    p = line.generator_pressure(flow, on_line)
    best, seen = None, set()
    for a, q in zip(p, flow):
        key = (round(a), round(q, 1))
        if q < 50 or key in seen:
            continue
        seen.add(key)
        end = line.before_valve(q, main, branch, a)[1]
        if end and (best is None or end < best[0]):
            best = (end, q, a, line.end_velocity(q, main, a))
    return best


# ---- supply pressure, valves ------------------------------------------------------------------
def nozzle_flow(area_mm2, cd, p1, p2, chi=1.0):
    return 3600 * cd * area_mm2 * 1e-6 * pipe.nozzle(p1, p2, chi)[0]


def reducing_valve_full():
    """kg/h of the reducing valve stuck fully open: chapter 25's value, and our own check of it."""
    own = nozzle_flow(math.pi / 4 * REDUCING_BORE ** 2, REDUCING_CD, 900.0, D("exposure_pressure"))
    value = read("ch25", "reducing_valve_full_open_flow")
    assert abs(own / value - 1) < 0.02
    return value


def relief_area(flow, p_atm):
    """mm2 of a relief valve passing `flow` kg/h at set pressure + 10 %."""
    p1 = RELIEF_SET_GAUGE * 1.1 + p_atm
    return flow / nozzle_flow(1.0, RELIEF_CD, p1, p_atm)


def inlet_area(flow, supply):
    return flow / nozzle_flow(1.0, VALVE_CD, supply, D("pulse_high_pressure"), D("supply_dryness"))


# ---- the day: steam, water, energy ------------------------------------------------------------
def day_balance(chamber, jackets, pipes, limit, morning, standing):
    """Steam (kg/d) and electricity (kWh/d) by the relations of the first design."""
    hot = 24 - D("sterilizer_day_start")
    sums = dict(chambers=D("cycles_design_day") * chamber, jackets=jackets * D("jacket_steam_flow") * hot,
                pipes=pipes * hot, morning=morning)
    s = sum(sums.values())
    r = (sums["jackets"] + sums["pipes"]) / s
    c = D("first_pass_permeate_tds")
    x = max(gen.blowdown(c, limit, r), 0.02)
    heat = gen.heat_per_kg(D("generator_pressure"), D("feed_tank_temperature"), x)
    h90 = steam.liquid(101.325, D("feed_tank_temperature")).h
    h22 = steam.liquid(101.325, D("room_temperature")).h
    makeup = s * (1 + x - r)
    e = (s * heat + makeup * (h90 - h22)) / 3600 / D("generator_electric_efficiency")
    return dict(steam=s, blow=x * s, x=x, makeup=makeup, energy=e, total=e + standing, **sums)


def double_count(chamber_day, jacket_day):
    """kWh/d: the fall of dryness 0.99 -> 0.97 on the way AND the pipe condensate (chapter 45)."""
    fall = steam.wet(D("generator_pressure"), 0.99).h - D("supply_enthalpy")
    return (chamber_day + jacket_day) * fall / 3600


def line_low(flow, on_line):
    return min(line.generator_pressure(flow, on_line))


# ---- all results ------------------------------------------------------------------------------
def results():
    r = {}
    r["pack"] = {n: (pack_check(n), pack_check(n, gas=3.5)) for n in range(2, 7)}
    r["cases"] = pack_cases()
    r["m_first"] = masses()
    r["m_early"] = masses(pulses=EVACUATIONS - 1, last_from_low=False)
    r["m"] = masses(SET_POINT, SUPPLY)
    r["m_hot"] = masses(SET_POINT, SUPPLY, HOT_DOORS)
    p_set = steam.p_sat(SET_POINT)
    r["p_set"] = p_set
    r["pump_min"] = sum(b - a for n, a, b in timeline() if n in ("evacuation", "exhaust", "drying"))
    r["seal"] = r["pump_min"] * D("vacuum_pump_fresh_water")
    r["soft"] = r["seal"] + D("exhaust_cooling_water_per_cycle")
    r["cycle_kwh"] = D("vacuum_pump_power") * r["pump_min"] / 60 + 0.5 * CYCLE / 60
    r["needed"] = D("cycles_design_day") / sched.machine_capacity(sched.HOURS, sched.EFFICIENCY, OCCUPIED)
    r["day"] = {k: day(k) for k in (4, 5)}
    r["day_first"] = day(4, D("sterilizer_occupied_time"), 0)
    r["years"] = {k: years(k) for k in (4, 5, 6)}
    r["fill"] = {k: least_filling(k) for k in (4, 5, 6, 7, 8)}
    r["group"] = {(k, n): group(k, n) for k, n in ((5, 5), (4, 5), (5, 6))}
    r["random"] = {k: random_days(k) for k in (4, 5)}
    # steam in time
    starts = r["day"][5][0]
    jackets = 5 * D("jacket_steam_flow")
    r["gap14"] = overlap(14, r["m"])
    r["gap"] = free_gap(r["m"])
    r["flow"] = flow_day(starts, r["m"], 5)
    r["flow_hot"] = flow_day(starts, r["m_hot"], 5)
    r["peak"], r["peak_hot"] = max(r["flow"]), max(r["flow_hot"])
    r["peak_long"] = runs(r["flow"], r["peak"] - 1e-6)
    one = max(f for *_, f in admissions(r["m"])) + jackets
    r["one"] = one
    q14 = flow_day(queue(14, 5), r["m"], 5)
    r["pipe"] = {(nm, k): worst_pipe(f, k) for nm, f in (("day", r["flow"]), ("queue", q14)) for k in (2, 3)}
    r["gaps"] = {}
    for g in (10, 14, 17):
        q, h = flow_day(queue(g, 5), r["m"], 5), flow_day(queue(g, 5), r["m_hot"], 5)
        r["gaps"][g] = (max(q), mean_15(q), max(h), mean_15(h), line_low(q, 2), line_low(q, 3))
    r["band"] = bad_band(r["m"])
    r["pipe32"] = worst_pipe(q14, 3, main="DN32")
    r["low"] = {(nm, k): min(line.generator_pressure(f, k)) for nm, f in (("day", r["flow"]), ("queue", q14))
                for k in (2, 3)}
    r["one_generator"] = r["gaps"][17][5]            # lowest generator pressure, starts 17 min apart, 3 generators
    r["pipe_one"] = line.before_valve(one, MAIN, BRANCH, r["one_generator"])[1]
    # pressures and valves
    r["relief_flow"] = reducing_valve_full()
    r["relief"] = {n: relief_area(r["relief_flow"], D(k)) for n, k in
                   (("Herat", "atmospheric_pressure"), ("Kabul", "atmospheric_pressure_kabul"))}
    first = max(f for *_, f in admissions(r["m"]))
    r["inlet"] = {p: inlet_area(first, p) for p in (400.0, SUPPLY)}
    r["heat_end"] = nozzle_flow(r["inlet"][SUPPLY], VALVE_CD, SUPPLY, p_set, D("supply_dryness"))
    r["door_kN"] = (p_set - D("atmospheric_pressure_kabul")) * math.pi / 4 * (D("door_gasket_diameter") / 1000) ** 2
    # generators
    q_kg = D("generator_heat_per_kg")
    r["reserve"] = {n: gen.reserve(800, 650, 150 * n, q_kg) for n in (2, 3)}
    # the day
    n, hot = D("cycles_design_day"), 24 - D("sterilizer_day_start")
    r["first_day"] = day_balance(D("steam_per_cycle_chamber"), 4, D("steam_line_condensate"), 500, 0, 0)
    dbl = double_count(n * sum(r["m"]), 5 * D("jacket_steam_flow") * hot)
    r["double"] = dbl
    r["day_sum"] = day_balance(sum(r["m"]), 5, 4.53, GENERATOR_LIMIT, morning(MACHINES),
                               STANDING_LOSS_THREE - STANDING_COUNTED)
    r["electric_day"] = r["day_sum"]["total"] + n * r["cycle_kwh"]
    r["need"] = {p: needed_before_valve(first + D("jacket_steam_flow"), p) for p in (400.0, SUPPLY)}
    r["door_design"] = 0.3 * math.pi / 4 * 1012.5 ** 2 / 1000
    r["door_kN2"] = r["door_kN"] * 1.0125 ** 2
    r["water_more"] = n * (r["soft"] - D("soft_water_per_cycle")) / 1000
    r["front"] = {k: 1.154 * k + (k + 1) * 1.0 for k in (5, 6, 7)}
    return r


def text(r):
    c = sched.clock
    L = ["PACK MODEL (chapter 11) IN THE PROJECT CHAMBER, limit y %.4f" % PACK_LIMIT,
         "evacuations   y at centre   with gas at its limit"]
    L += [f"  {k}           {a:8.4f}      {b:8.4f}" for k, (a, b) in r["pack"].items()]
    L += ["  4 evacuations: constant pressure, with gas, 5 evac. with gas; rising pressure"]
    L += [f"    {k:24s}" + " ".join(f"{x:.3f}" for x in v) for k, v in r["cases"].items()]
    L += ["", "CYCLE", f"  cycle {CYCLE:.2f} min (first 46), occupied {OCCUPIED:.2f} min (first 56)"]
    for name, key in (("first design, 134 C, 400 kPa", "m_first"), ("heating straight from 150 kPa", "m_early"),
                      ("revised, 135.5 C, 360 kPa", "m"), ("revised, doors 118 C", "m_hot")):
        L.append(f"  {name:32s}" + " ".join(f"{x:.3f}" for x in r[key]) + f"  sum {sum(r[key]):.3f} kg")
    L += [f"  set point {SET_POINT} C = {r['p_set']:.1f} kPa; door force Kabul {r['door_kN']:.1f} kN on 1000 mm",
          f"    on 1012.5 mm {r['door_kN2']:.1f}, design {r['door_design']:.1f} kN",
          f"  pump {r['pump_min']:.1f} min, seal water {r['seal']:.1f} L, soft water {r['soft']:.1f} L",
          f"  electricity {r['cycle_kwh']:.3f} kWh per cycle",
          "", "FLEET", f"  machines needed on the design day {r['needed']:.3f}",
          f"  first design, 4 machines: last load out {c(r['day_first'][0][-1] + 56)}"]
    for k, (s, q) in r["day"].items():
        L.append(f"  {k} machines, interval 14: last load out {c(s[-1] + OCCUPIED)}, largest queue {q:.1f} units")
    for k, v in r["random"].items():
        L.append(f"  {k} machines, random days with delays: last out, median {c(v['end_median'])}, 90 % {c(v['end_90'])}")
    L += ["  years until too few: " + ", ".join(f"{k}: {v:.1f}" for k, v in r["years"].items()),
          "  least filling: " + ", ".join(f"{k}: {v:.3f}" for k, v in r["fill"].items()),
          "  work together: " + ", ".join(f"{k} of {n}: {v:.4f}" for (k, n), v in r["group"].items()), "  front (m): " + ", ".join(f"{k}: {v:.1f}" for k, v in r["front"].items())]
    L += ["", "STEAM IN TIME", f"  one admission {r['one']:.1f}, highest instant {r['peak']:.1f} kg/h for {r['peak_long']:.1f} min",
          f"  with doors at 118 C {r['peak_hot']:.1f} kg/h",
          f"  one admission, generator at {r['one_generator']:.1f} kPa: before valve {r['pipe_one']:.0f} kPa",
          f"  gap 14: {r['gap14'][1]:.1f} min together; no overlap from {r['gap']:.1f} min"]
    L += [f"  the first pulse meets a heating for gaps between {r['band'][0]:.1f} and {r['band'][1]:.1f} min",
          "  gap, five machines without pause: peak, 15 min mean; doors 118 C: the same; lowest generator pressure with 2, 3"]
    L += [f"    {g:2d} min  " + " ".join(f"{x:.0f}" for x in v) for g, v in r["gaps"].items()]
    for (nm, k), v in r["pipe"].items():
        L.append(f"  {nm:5s} {k} generators: lowest {r['low'][nm, k]:.0f}; valve {v[0]:.0f} at {v[1]:.0f} kg/h, {v[3]:.1f} m/s")
    L += [f"  main DN32, queue, 3 generators: before valve {r['pipe32'][0]:.0f} kPa, {r['pipe32'][3]:.1f} m/s",
          "", "PRESSURE AND VALVES", f"  reducing valve stuck open {r['relief_flow']:.0f} kg/h",
          "  relief opening " + ", ".join(f"{k} {v:.0f} mm2 (d {math.sqrt(4 * v / math.pi):.1f} mm)" for k, v in r["relief"].items()),
          "  inlet valve " + ", ".join(f"{k:.0f} kPa: {v:.1f} mm2" for k, v in r["inlet"].items())
          ,
          f"  the larger opening passes {r['heat_end']:.0f} kg/h into a chamber at the set point",
          "  fully open reducing valve needs " + ", ".join(f"{v:.0f} kPa for supply {k:.0f}" for k, v in r["need"].items()),
          f"  relief valve must be closed again at {CLOSED_AGAIN:.0f} kPa gauge; normal pressure in Kabul {SUPPLY - D('atmospheric_pressure_kabul'):.0f}",
          "", "GENERATORS", "  reserve 800 to 650 kPa with feed: " + ", ".join(f"{k}: {v:.2f} kg" for k, v in r["reserve"].items())]
    for name in ("first_day", "day_sum"):
        b = r[name]
        L += [f"  {name}: steam {b['steam']:.1f} kg/d = chambers {b['chambers']:.1f} + jackets {b['jackets']:.1f}",
              f"    + pipes {b['pipes']:.1f} + morning {b['morning']:.1f}; blowdown {b['x']:.4f}, {b['blow']:.1f} kg",
              f"    make-up {b['makeup']:.1f} kg; electricity {b['energy']:.1f}, with standing losses {b['total']:.1f} kWh/d"]
    L += ["  morning after a night: " + ", ".join(f"{k} machines {morning(k):.1f} kg" for k in (4, 5)),
          f"    five machines: {morning(5) / HEATING[2]:.2f} h with two generators, {morning(5) / HEATING[3]:.2f} h with three",
          "  after days off, least: " + ", ".join(f"{k}: {after_days_off(k):.0f} kg" for k in (4, 5)),
          f"  electricity of the steam side and the cycles: {r['electric_day']:.1f} kWh on the design day"]
    L += [f"  pipe loss counted twice (kept): {r['double']:.1f} kWh/d; soft water + {r['water_more']:.3f} m3/d"]
    return L


def hand_over(r):
    out = {}

    def put(key, value, unit, note, tag="computed", source="companion/revised_steam/revised_steam.py"):
        if isinstance(value, float):
            value = round(value, 4)
        out[key] = dict(value=value, unit=unit, note=note, tag=tag, source=source, retrieved=DATE)
    A = "assumed"
    b = r["day_sum"]
    put("evacuations_per_cycle", EVACUATIONS, "", "first value 3; with 3 the pack of chapter 11 stays "
        "colder than its limit, with 4 the base pack passes, but not every unfavourable case; only the test on the real machine decides", A)
    put("steam_pulses_per_cycle", EVACUATIONS - 1, "", "first value 3, unchanged: the fourth evacuation has no pulse after it, the heating follows", A)
    put("exposure_phase_time", EXPOSURE_PHASE, "min", "first value 4; 15 s equilibration are added so that 4 min can be proved (chapter 22)", A)
    put("operating_set_point", SET_POINT, "C", "first value 134, which stays the lower limit of the band; control needs room above it (chapter 22)", A)
    put("operating_set_pressure", r["p_set"], "kPa", "absolute; first value 304.2 at 134 C; saturation pressure at the set point")
    put("cycle_time", CYCLE, "min", "first value 46; fourth evacuation 2.5 min and equilibration 0.25 min added")
    put("sterilizer_occupied_time", OCCUPIED, "min", "first value 56; cycle + 10 min loading and unloading")
    put("steam_admission_masses", [round(x, 3) for x in r["m"]], "kg", "first values 3.536, 1.949, 1.249, 4.552; set point 135.5 C and supply 360 kPa")
    put("steam_per_cycle_chamber", sum(r["m"]), "kg", "first value 11.286; the heating from 10 kPa now has its own evacuation; higher set point adds the rest")
    put("steam_per_cycle_chamber_hot_doors", sum(r["m_hot"]), "kg", "first value 11.286 with doors at 90 C; doors at 118 C in continuous work (chapter 19)")
    put("vacuum_pump_time_per_cycle", r["pump_min"], "min", "first value 30.5; one evacuation more")
    put("seal_water_per_cycle", r["seal"], "L", "first value 152.5; 5 L/min for the longer pump time")
    put("soft_water_per_cycle", r["soft"], "L", "first value 252.7; seal water + cooling water of the exhaust")
    put("electric_energy_per_cycle", r["cycle_kwh"], "kWh", "first value 1.908; longer pump and control time, pump 3 kW")
    put("soft_water_increase_design_day", r["water_more"], "m3/d", "first value 0; 54 loads with one evacuation more")
    put("vacuum_pump_flow", PUMP_FLOW, "m3/h", "first value 60; the warm seal water of the summer needs more (chapter 21)", A, "chapter 21, ch21_pump.py")
    put("start_interval", START_INTERVAL, "min", "first value 10; more even steam demand with a full waiting room (chapter 20)", A)
    put("start_interval_cold_machine", math.ceil(r["gap"]), "min", "no first value; the first cycle of a machine with cooled doors starts this long after the start before it, so that its large first pulse meets no heating", A)
    put("start_interval_without_overlap", r["gap"], "min", "first value 14.5 (chapter 19); the fourth evacuation moves the heating 2.5 min later")
    put("sterilizers_needed_design_day", r["needed"], "", "first value 3.952; the longer cycle")
    put("sterilizers_working_design_day", MACHINES, "", "first value 4 and one spare; with the longer cycle four are not enough on the design day")
    put("sterilizer_places", PLACES, "", "first value 5 (chapter 20: 6); the sixth restores a spare, the seventh covers lower filling", A)
    put("years_until_four_are_too_few", r["years"][4], "a", "first value 10.0 with whole loads; the longer cycle")
    for k, name, gap in ((4, "four", OCCUPIED / 4), (5, "five", OCCUPIED / 5), (6, "six", 765 / 78), (7, "seven", 765 / 91)):
        put(f"least_filling_{name}_machines", r["fill"][k], "", f"first values 0.85, 0.68, 0.565 and 0.49 for four to seven; whole loads by machine time; needs a start at most every {gap:.2f} min")
        put(f"start_interval_limit_{name}_machines", round(gap, 2), "min", "no first value; longest start interval that lets the machines do these loads")
    put("starts_per_day_limit", math.floor(900 / START_INTERVAL), "", "no first value; 15 h with one start every 14 min, for any number of machines")
    put("least_filling_start_interval", D("units_design_day") / 8 / math.floor(900 / START_INTERVAL), "", "no first value; with 14 min between starts, five or more machines; 0.85 if 15 % of the time is lost")
    put("start_interval_band_with_overlap", list(r["band"]), "min", "first value 14.5 as least gap; limits (excluded) of the start gaps for which the first pulse meets a heating in the revised cycle; 9.5 to 10.5 is free of it, 14 is not")
    put("steam_quarter_hour_queue_14", r["gaps"][14][1], "kg/h", "first value 61.1 for the first schedule; five machines without pause, 14 min, cold doors, jackets included")
    put("steam_quarter_hour_queue_10", r["gaps"][10][1], "kg/h", "first value 89 in chapter 20 for the first cycle; the same with 10 min")
    put("last_load_out_five_machines", (r["day"][5][0][-1] + OCCUPIED) / 60, "h", "first value 23.92 with four machines; clock time")
    put("last_load_out_four_machines", (r["day"][4][0][-1] + OCCUPIED) / 60, "h", "first value 23.92; clock time, more than 24 = after midnight")
    put("sterilizer_group_availability_design_day", r["group"][5, 5], "", "first value 0.9944 (chapter 20) for four of five; five of five on the design day, no spare")
    put("last_load_out_random_four_machines", r["random"][4]["end_median"] / 60, "h", "first value 25.65 (chapter 20, interval 14); median of 2000 random days with delays, new cycle")
    put("last_load_out_random_five_machines", r["random"][5]["end_median"] / 60, "h", "first value 24.08 (chapter 20, interval 14); median of 2000 random days with delays, new cycle")
    put("maintenance_days_per_machine", MAINTENANCE_DAYS, "d/a", "first value 4 (chapter 20); 118 h/a of planned work in chapter 42, on 350 working days", A)
    put("sterilizer_group_availability", r["group"][4, 5], "", "first value 0.9944 (chapter 20) for four of five; repairs and 8 maintenance days")
    put("sterilizer_supply_pressure", SUPPLY, "kPa", "absolute; first value 400, above the design pressure of jacket and chamber (300 kPa gauge)", A)
    put("jacket_relief_set_pressure", RELIEF_SET_GAUGE, "kPa", "gauge, at most; no first value: the first design had no relief valve after the reducing valve", A)
    put("jacket_relief_closed_again", CLOSED_AGAIN, "kPa", "gauge, at least; no first value; the normal pressure in Kabul is 278, so the valve may fall at most 7 % below its set pressure; the maker must confirm", A)
    put("jacket_relief_flow", r["relief_flow"], "kg/h", "no first value; reducing valve stuck fully open, 900 kPa before it")
    put("jacket_relief_opening", max(r["relief"].values()), "mm2", "no first value; discharge coefficient 0.65 is assumed; the certified capacity of the maker decides")
    put("inlet_valve_opening", r["inlet"][SUPPLY], "mm2", "first value %.1f at 400 kPa; the lower supply pressure needs a larger opening" % r["inlet"][400.0])
    put("steam_main_size", 25, "mm", "nominal; first value DN20, main and branches; too much pressure drop when two machines meet (chapter 25)", A)
    put("steam_peak_instant_machines", r["peak"], "kg/h", "first value 148.0, the highest minute mean of the first schedule; five jackets, two machines together")
    put("steam_peak_instant_generator_outlet", r["peak"] + 4.53, "kg/h", "first value 148.0; the same with the condensate of the DN25 lines")
    put("steam_peak_instant_hot_doors", r["peak_hot"], "kg/h", "first value 148.0; two machines together in continuous work, doors at 118 C")
    put("steam_peak_one_admission", r["one"], "kg/h", "first value 148.0 with four jackets; one first pulse and five jackets")
    put("steam_line_condensate", 4.53, "kg/h", "first value 4.02; DN25 lines have more surface (chapter 25)", "computed", "chapter 25, ch25_results.py")
    put("lowest_pressure_before_valve", min(r["pipe"][n, 3][0] for n in ("day", "queue")), "kPa", "no first value; DN25, three generators on line, two machines together")
    put("pressure_needed_before_valve", r["need"][SUPPLY], "kPa", "absolute; first value 520 for a supply of 400 kPa, kept as a rounded limit on the safe side")
    put("morning_steam_after_night", morning(MACHINES), "kg", "first value 0 in the day total; 61.1 (chapter 23) is for four machines, this one for all five of the design day")
    put("morning_steam_after_days_off", after_days_off(MACHINES), "kg", "first value 0 in the day total; five machines, shells and door plates only: a lower bound (112 for four)")
    put("morning_time_two_generators", morning(MACHINES) / HEATING[2], "h", "first value 0.88 for four machines (chapter 23); five machines, two generators")
    put("morning_time_three_generators", morning(MACHINES) / HEATING[3], "h", "first value 0.56 for four machines (chapter 23); five machines, three generators")
    put("door_force_set_point_kabul", r["door_kN2"], "kN", "first value 174.84 at 134 C on 1000 mm; set point 135.5 C, pressure up to 1012.5 mm")
    put("generators_on_line", 3, "", "first value 2 and one cold spare; all three hot and connected in the working hours (chapter 23)", A)
    put("generator_steam_reserve", r["reserve"][2], "kg", "first value 5.36; feed water runs while the pressure falls from 800 to 650 kPa, two generators")
    put("generator_steam_reserve_three", r["reserve"][3], "kg", "first value 5.36 for two; three hot generators, feed water running")
    put("generator_water_tds_limit", GENERATOR_LIMIT, "mg/L", "first value 500; less carry-over (chapter 24); the maker's limit rules", A)
    put("blowdown_design_day", b["blow"], "kg/d", "first value 36.2; lower limit of the generator water and more steam")
    put("steam_design_day", b["steam"], "kg/d", "first value 789.3; morning warming of five machines, five jackets, DN25 lines and the revised cycle added")
    put("makeup_water_design_day", b["makeup"], "kg/d", "first value %.1f; more steam and more blowdown" % D("makeup_water_design_day"))
    put("steam_electric_energy_design_day", b["total"], "kWh/d", "first value 592.1; morning steam, revised cycle and standing losses added; contains %.1f kWh/d of pipe loss counted twice, kept as a named margin (chapter 45)" % r["double"])
    put("electric_energy_steam_and_cycles", r["electric_day"], "kWh/d", "first value 695.1 (592.1 + 103.0); the water plant is not in it")
    return out


def main():
    r = results()
    lines = [y for x in text(r) for y in (textwrap.wrap(x, 78, subsequent_indent="      ") if len(x) > 78 else [x])]
    write_output(__file__, "revised_steam", lines)
    publish("revised_steam", hand_over(r))


if __name__ == "__main__":
    main()
