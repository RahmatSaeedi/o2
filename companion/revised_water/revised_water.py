"""Revised values of the water side: what the chapters found, against the first design.

    python companion/revised_water/revised_water.py

companion/design stays the FIRST design. This program calculates the values that
replace it where a chapter showed a slip or a weak point, and publishes them:

    from bookdata import read
    read("revised_water", "carbon_volume_total")          # Herat
    read("revised_water", "resin_volume_per_vessel_kabul")

Nothing here says that a plant is ready for patients.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
sys.path[:0] = [UP] + [os.path.join(UP, c) for c in ("ch28", "ch29", "ch30", "ch27", "ch12")]

import ch12_water as W                                               # noqa: E402
import ch27_pretreatment as P                                        # noqa: E402
import ch28_model as M                                               # noqa: E402
import ch28_sizing as S                                              # noqa: E402
import ch29_skid as K                                                # noqa: E402
import ch30_tank as T                                                # noqa: E402
from bookdata import constant, publish, read, write_output           # noqa: E402
from ch14.ch14_film import beta_film                                 # noqa: E402

DATE = "2026-12-25"
D = M.D
SITES = {"": "Herat", "_kabul": "Kabul"}

# ---- choices of this program (tag "assumed"); everything else is calculated
PHI = 0.93                    # osmotic coefficient, derived in chapter 13
READING = 0.909               # calculated / measured conductivity, median of 186 wells (ch 17)
CARBON = 340.0                # L, two beds of 170 L
RESIN = {"": 300.0, "_kabul": 500.0}
FILTER_D, FILTERS = 0.60, 2
WASH, WASH_MIN = 50.0, 10.0   # m/h, min
STAGES = 23
STOP = 1.55                   # MPa gauge, independent high-pressure switch
PIPE = 1.90                   # MPa gauge, design pressure of the steel pipe
MOTOR, DRIVE = 0.88, 0.95     # as chapter 29
START_LOWER = 0.05            # first winter: recovery one step below the design value
SUCTION_LIMIT = 0.30          # MPa gauge, largest suction pressure of the high-pressure pump at zero flow
NIGHT_DRAIN_OTHER = 23.6 - 19.9     # m3/h in the drain beside the backwash (ch 43, lesson h)

# the steam side sends more water: fourth evacuation (soft water), larger make-up of the generators (permeate)
SOFT_MORE = read("revised_steam", "soft_water_increase_design_day")            # m3/d
MAKEUP = read("revised_steam", "makeup_water_design_day") / 1000               # m3/d

rows: dict = {}


def dk(key, site=""):
    """Design value of a city; a key without the suffix is equal in both."""
    try:
        return D(key + site)
    except KeyError:
        return D(key)


def put(key, value, unit, note, source, tag="computed"):
    if isinstance(value, float):
        value = float(f"{value:.5g}")
    rows[key] = dict(value=value, unit=unit, note=note, tag=tag, source=source, retrieved=DATE)
    return value


def wrap(line, width=78):
    out = []
    while len(line) > width:
        cut = line.rfind(" ", 0, width)
        out.append(line[:cut])
        line = "    " + line[cut + 1:]
    return out + [line]


def out(name, lines):
    write_output(__file__, name, [y for x in lines for y in wrap(x)])


# ------------------------------------------------------------------ raw water
def raw_water():
    lines = []
    put("osmotic_coefficient", PHI, "", "first value 0.95; chapter 13 derives 0.93 for natural water", "chapter 13", "assumed")
    for s, name in SITES.items():
        w, ph = P.raw_water(s), dk("raw_ph", s)
        _, si, _, co2, _ = W.full(w, ph=ph)
        pi = dk("raw_osmotic_pressure", s) * PHI / D("osmotic_coefficient")
        kappa = dk("raw_conductivity", s) / READING
        put("raw_osmotic_pressure" + s, pi, "MPa", f"first value {dk('raw_osmotic_pressure', s):.4f}; coefficient 0.93 for 0.95",
            "first value x 0.93 / 0.95")
        put("raw_conductivity" + s, round(kappa, -1), "uS/cm", f"first value {dk('raw_conductivity', s):.0f}; the formula reads 9 % low "
            "against 186 wells (chapter 17); an estimate until it is measured", "first value / 0.909")
        put("raw_calcite_index" + s, si["calcite"], "", f"first value {dk('raw_langelier_index', s):.2f} by the short Langelier formula; "
            "this one with activities and ion pairs", "speciation program of chapter 12, 25 C")
        put("raw_carbon_dioxide" + s, co2 * 44.01, "mg/L", f"first value {dk('raw_carbon_dioxide', s):.1f} without activity coefficients",
            "speciation program of chapter 12, 25 C")
        lines += [f"{name}: osmotic pressure {pi:.4f} MPa (first {dk('raw_osmotic_pressure', s):.4f})",
                  f"  conductivity {kappa:.0f} uS/cm (first {dk('raw_conductivity', s):.0f})",
                  f"  calcite index {si['calcite']:+.2f} (short formula {dk('raw_langelier_index', s):+.2f})",
                  f"  dissolved CO2 {co2 * 44.01:.1f} mg/L (first {dk('raw_carbon_dioxide', s):.1f})"]
    a = S.project()["p"]
    pi93 = D("softened_osmotic_pressure") / D("softened_tds") * PHI / D("osmotic_coefficient")
    b = M.operate(D("first_pass_permeate_flow"), D("first_pass_recovery"), S.feed_mix("")[1], 10, pi=pi93)["p"]
    lines.append(f"effect of 0.93 on the winter feed pressure: {1000 * (b - a):+.1f} kPa of {1000 * a:.0f}")
    out("a_raw_water", lines)


# ------------------------------------------------------------------ membranes
def film_factor(element, t):
    """Film model of chapter 14; the 4-inch element is scaled to 37 m2 by its area."""
    q = (element["q"] + element["qc"]) / 2 * 37 / M.AREA
    return beta_film(q, element["j"], t)[0]


def line_of_nine(site, qp=None, y=None, **kw):
    """Array 1:1:1 at a design point; recycle only as far as the last element needs."""
    qp, y = qp or D("first_pass_permeate_flow"), y or dk("first_pass_recovery", site)
    pi = dk("softened_osmotic_pressure", site) / dk("softened_tds", site)
    return M.operate(qp, y, S.feed_mix(site)[1], dk("raw_water_temperature_winter", site), array=(1, 1, 1), pi=pi, **kw)


def silica_at_wall(site, returned, qp=None, y=None):
    """(film factor of the last element, silica at the wall, solubility) in winter."""
    qp, y = qp or D("first_pass_permeate_flow"), y or dk("first_pass_recovery", site)
    r, t = line_of_nine(site, qp, y), dk("raw_water_temperature_winter", site)
    share = second_concentrate() / (qp / y) if returned else 0.0
    b = film_factor(r["run"][-1][1], t)
    return b, b * dk("raw_silica", site) * (1 - share) / (1 - y), S.solubility(t)


def second_concentrate():
    """m3/h of second-pass concentrate while that pass runs."""
    return D("second_pass_permeate_flow") * (1 / D("second_pass_recovery") - 1)


def pump_head(flow, speed=1.0):
    return STAGES / 19 * K.head(flow, speed)


def pump_point(flow, rise, t):
    """Speed ratio, pump efficiency and electric power for a duty (rise in MPa)."""
    lo, hi = 0.4, 1.2
    for _ in range(50):
        s = (lo + hi) / 2
        lo, hi = (s, hi) if K.density(t) * K.G * pump_head(flow, s) / 1e6 < rise else (lo, s)
    eta = K.table("efficiency_pct", flow / s) / 100
    return s, eta, flow / 3600 * rise * 1000 / (eta * MOTOR * DRIVE)


def membranes():
    put("first_pass_array", [1, 1, 1], "housings", "first value 2:1, where first-stage elements fall below 0.70 m3/h; "
        "three housings of three elements in line keep every element inside the limits", "chapter 28 and this program", "computed")
    lines, res = [], {}
    suction = D("pump_suction_pressure")
    for s, name in SITES.items():
        t = dk("raw_water_temperature_winter", s)
        old, new = S.project(s), line_of_nine(s)
        aged = line_of_nine(s, age_a=0.72)
        rise = new["p"] - suction
        need = lambda p: (p - suction) * 1e6 / (K.density(t) * K.G)                 # noqa: E731
        speed, eta, kw = pump_point(new["q"], rise, t)
        head = pump_head(new["q"])
        res[s] = dict(new=new, aged=aged, kw=kw, eta=eta)
        housing = [1000 * sum(e["drop"] for _, e in new["run"][i:i + 3]) for i in (0, 3, 6)]
        put("first_housing_pressure_drop" + s, housing[0], "kPa", "clean, winter; in the first array one housing carried half the flow; "
            "range of the transmitter 0 to 0.2 MPa, first 0 to 0.1", "march of chapter 28")
        put("membrane_pressure_drop" + s, sum(housing), "kPa", "clean, winter, three housings in line; first reference value 52 kPa",
            "march of chapter 28")
        cold = line_of_nine(s, y=dk("first_pass_recovery", s) - START_LOWER)
        cold72 = line_of_nine(s, y=dk("first_pass_recovery", s) - START_LOWER, age_a=0.72)
        put("first_pass_feed_pressure_first_winter_fouled" + s, cold72["p"], "MPa gauge", "recovery of the first winter, permeability at "
            "0.72 of new: the highest need of the pump", "march of chapter 28")
        put("first_pass_least_element_concentrate" + s, new["least"], "m3/h", f"first array {old['least']:.3f}; limit 0.70",
            "march of chapter 28")
        put("first_pass_highest_element_recovery" + s, new["ymax"], "", f"first array {old['ymax']:.3f}; limit 0.17 for this water",
            "march of chapter 28")
        put("first_pass_recycle_flow" + s, new["recycle"], "m3/h", f"first value {dk('first_pass_recycle_flow', s):.3f}",
            "0.70 m3/h in the last housing - concentrate")
        put("first_pass_feed_pressure_winter" + s, new["p"], "MPa gauge", f"first value {old['p']:.3f}; higher because all water passes "
            "nine elements in line", "march of chapter 28")
        put("first_pass_feed_pressure_winter_fouled" + s, aged["p"], "MPa gauge", "the same with water permeability at 0.72 of new "
            "(first design counts 0.80)", "march of chapter 28")
        put("first_pass_pump_power" + s, kw, "kW", f"first value {dk('first_pass_pump_power', s):.3f} with efficiency 0.50",
            "flow x pressure rise / read efficiency x motor 0.88 x drive 0.95")
        put("high_pressure_pump_efficiency" + s, eta * MOTOR * DRIVE, "", "first value 0.50 was an assumption; read pump x motor x drive",
            "chapter 29 pump curve")
        put("high_pressure_pump_margin" + s, head / need(new["p"]) - 1, "", "head at the design flow, full speed / head needed - 1",
            "curve of chapter 29 scaled by the number of stages")
        lines += [f"{name}, winter, aged membranes",
                  f"  2:1   p {old['p']:.3f}  least {old['least']:.3f}  highest recovery {old['ymax']:.3f}",
                  f"  1:1:1 p {new['p']:.3f}  least {new['least']:.3f}  highest recovery {new['ymax']:.3f}"
                  f"  pump {new['q']:.2f} m3/h, recycle {new['recycle']:.3f}",
                  f"  1:1:1 at 0.72 of new: {aged['p']:.3f} MPa",
                  f"  head needed {need(new['p']):.1f} m, at 0.72 {need(aged['p']):.1f} m; 19 stages {head * 19 / STAGES:.1f},"
                  f" {STAGES} stages {head:.1f} m",
                  f"  loss of the housings {housing[0]:.0f} + {housing[1]:.0f} + {housing[2]:.0f} = {sum(housing):.0f} kPa",
                  f"  first winter: pump {cold['q']:.2f} m3/h, {cold['p']:.3f} MPa, at 0.72 {cold72['p']:.3f} MPa = {need(cold72['p']):.1f} m;"
                  f" {STAGES} stages {pump_head(cold72['q']):.1f} m; first housing"
                  f" {1000 * sum(e['drop'] for _, e in cold['run'][:3]):.0f} kPa",
                  f"  speed {speed:.3f}, total efficiency {eta * MOTOR * DRIVE:.3f}, {kw:.3f} kW"]
    summer = S.project(season="summer", array=(1, 1, 1))
    put("first_pass_permeate_tds", summer["cp"], "mg/L", f"first value {D('first_pass_permeate_tds'):.1f}; summer, aged membranes",
        "march of chapter 28")
    shut = K.density(10) * K.G * pump_head(0.0) / 1e6
    put("high_pressure_pump_stages", STAGES, "", "first pump 19 stages; too weak for 1:1:1 in Kabul; stage count scaled linearly, the "
        "maker's own curve decides", "this program", "assumed")
    put("highest_skid_pressure", shut + suction, "MPa gauge", "first value 1.452 with 19 stages; closed valve, suction 0.20, full speed",
        "suction + shut-off head")
    put("pump_suction_pressure_limit", SUCTION_LIMIT, "MPa gauge", "no first value: it was only an example; largest suction at zero flow, "
        "held by a pressure-reducing valve at the inlet and a relief valve before the pump; without it the pipe pressure is not proved",
        "chosen, this program", "assumed")
    top = put("highest_skid_pressure_booster_shut", shut + SUCTION_LIMIT, "MPa gauge", "the same with the largest suction allowed at zero flow, 0.30",
              "0.30 + shut-off head")
    put("high_pressure_stop", STOP, "MPa gauge", "first value 1.35, below the pressure that 1:1:1 needs in Kabul", "chosen between the "
        "highest need and the closed-valve pressure", "assumed")
    put("high_pressure_pipe_design_pressure", PIPE, "MPa gauge", "first value 1.6; must lie above the closed-valve pressure",
        "chosen, this program", "assumed")
    put("high_pressure_pipe_test_pressure", 1.5 * PIPE, "MPa gauge", "first value 2.40; steel pipe alone, without the housings",
        "1.5 x design pressure")
    lines.append(f"closed valve: {shut + suction:.3f} MPa, booster shut {top:.3f}; stop {STOP}, pipe {PIPE}, housing 2.07")
    lines.append(f"largest suction: pipe {PIPE - shut:.3f}, housing {2.07 - shut:.3f} MPa; raw water at 0.25 with a booster that adds"
                 f" {suction - 0.25 + 0.192:.3f} gives at least {0.25 + suction - 0.25 + 0.192:.3f} at zero flow: a limit is needed")
    lines.append(f"end force of the pipe at {PIPE} MPa on 102 mm: {PIPE * math.pi / 4 * 102 ** 2 / 1000:.1f} kN")
    out("b_membranes", lines)

    lines = ["silica at the wall of the last element, winter, film model of chapter 14"]
    limits = {}
    for s, name in SITES.items():
        y0 = dk("first_pass_recovery", s)
        put("first_winter_recovery" + s, round(y0 - START_LOWER, 2), "", f"design value {y0:.2f} stays; first winter one step lower until "
            "a silica balance closes", "this program", "assumed")
        b = silica_at_wall(s, True)[0]
        put("silica_polarisation_factor" + s, b, "", "first value 1.10, from a maker's rule for a larger element and warmer water; "
            "last element, winter, correlation not tested on this element", "film model of chapter 14")
        for y, qp, back in ((y0, 1.2, True), (y0 - .05, 1.2, True), (y0, 1.2, False), (y0 - .1, 1.0 if s else 1.2, False)):
            b, wall, sol = silica_at_wall(s, back, qp, round(y, 2))
            limits[s, round(y, 2), back] = wall / sol
            lines.append(f"  {name} recovery {y:.2f} permeate {qp} second pass {'on ' if back else 'off'}: factor {b:.2f}, wall {wall:.0f},"
                         f" solubility {sol:.0f}, ratio {wall / sol:.2f}")
        put("recovery_second_pass_off" + s, round(y0 - .1, 2), "", f"design value {y0:.2f}; no second-pass concentrate dilutes the silica then",
            "film model of chapter 14 with the silica of the well")
        put("silica_wall_ratio_design" + s, limits[s, y0, True], "", "silica at the wall / solubility at the design recovery with "
            "second-pass concentrate returned", "film model of chapter 14")
        put("silica_wall_ratio_first_winter" + s, limits[s, round(y0 - .05, 2), True], "", "the same one step lower",
            "film model of chapter 14")
    for s, name in SITES.items():
        y1 = round(dk("first_pass_recovery", s) - START_LOWER, 2)
        b, wall, sol = silica_at_wall(s, True)
        share = second_concentrate() / (1.2 / dk("first_pass_recovery", s))
        top = 1 - b * dk("raw_silica", s) * (1 - share) / sol
        flow, trip = 1.2 * (1 / y1 - 1), math.ceil(120 * (1 / top - 1)) / 100
        alarm = round(0.95 * flow, 2)
        put("silica_recovery_limit" + s, top, "", f"first value {dk('first_pass_recovery_limit', s):.3f} with the factor 1.10; film model, "
            "second-pass concentrate returned", "1 - factor x diluted silica / solubility")
        put("drain_flow_first_winter" + s, flow, "m3/h", f"first value {dk('first_pass_concentrate_flow', s):.3f}; recovery {y1:.2f}",
            "1.2 x (1 / recovery - 1)")
        put("drain_flow_alarm_first_winter" + s, alarm, "m3/h", "5 % below the drain flow of the first winter", "0.95 x drain flow")
        put("drain_flow_trip_first_winter" + s, trip, "m3/h", "drain flow at the silica limit of the film model, rounded up; valid until the "
            "silica balance closes", "1.2 x (1 / limit - 1)")
        lines.append(f"  {name}: limit {top:.3f}; first winter drain {flow:.3f}, alarm {alarm:.2f}, trip {trip:.2f} m3/h")
        # second pass off: nothing dilutes the silica, so the drain flow must be raised first
        qp = 1.0 if s else 1.2
        lo, hi = 0.4, 1.5
        for _ in range(40):
            mid = (lo + hi) / 2
            _, wall, sol = silica_at_wall(s, False, qp, qp / (qp + mid))
            lo, hi = (lo, mid) if wall < sol else (mid, hi)
        off = qp * (1 / (dk("first_pass_recovery", s) - .1) - 1)
        off_trip = trip if s else math.ceil(100 * hi) / 100
        put("drain_flow_second_pass_off" + s, off, "m3/h", f"no first value; second pass standing, permeate {qp} m3/h, recovery "
            f"{dk('first_pass_recovery', s) - .1:.2f}", "permeate x (1 / recovery - 1)")
        put("drain_flow_alarm_second_pass_off" + s, 0.95 * off, "m3/h", "no first value; 5 % below that drain flow", "0.95 x drain flow")
        put("drain_flow_trip_second_pass_off" + s, off_trip, "m3/h", f"no first value; wall silica reaches the solubility at {hi:.3f} m3/h"
            + ("; the first-winter trip serves both states" if s else "; above the first-winter trip, so two settings are needed"),
            "film model of chapter 14 without second-pass concentrate")
        lines.append(f"    second pass off: drain {off:.2f}, alarm {0.95 * off:.2f}, limit {hi:.3f}, trip {off_trip:.2f}")
    put("permeate_flow_second_pass_off_kabul", 1.0, "m3/h", "first value 1.2; keeps the feed at 2.0 m3/h with recovery 0.50",
        "this program", "assumed")
    out("c_silica", lines)
    return res


# ------------------------------------------------------- second pass and tank
def closed_salt(season, hours, day, passage=0.03):
    """Tank salt and second-pass concentrate, mean of the day (balance of chapter 28)."""
    y2, back = D("second_pass_recovery"), second_concentrate()
    surplus = D("second_pass_permeate_flow") * hours - D("dialysis_water_design_day")
    q1, y = D("first_pass_permeate_flow"), D("first_pass_recovery")
    share, c2 = back / (q1 / y), D("second_pass_concentrate_tds")
    for _ in range(100):
        fresh = (1 - share) * D("softened_tds") + share * c2
        cp = M.operate(q1, y, fresh, D(f"raw_water_temperature_{season}"), array=(1, 1, 1))["cp"]
        tank = day * cp / (day + surplus * (1 - passage))
        new = tank * (1 - y2 * passage) / (1 - y2)
        if abs(new - c2) < 1e-6:
            break
        c2 = new
    return tank, c2


def second_pass():
    conc, q1 = second_concentrate(), D("first_pass_permeate_flow")
    plant = T.plant()
    more = MAKEUP / sum(plant["makeup"])
    use = T.net_demand([more * x for x in plant["makeup"]], plant["rinse"], plant["dialysis"], [conc] * 24, D("permeate_loss_fraction"))
    day = sum(use)
    run = day / q1
    r = dict(day=day, run=run, conc=conc, returned=conc * run, drained=conc * (24 - run), use=use)
    put("second_pass_run_hours", 24.0, "h/d", "first value 18.75; the loop water never stands still", "decision, chapter 31", "assumed")
    put("second_pass_concentrate_design_day", 24 * conc, "m3/d", f"first value {D('second_pass_concentrate_design_day'):.2f}",
        "0.2735 m3/h x 24 h")
    put("second_pass_concentrate_returned", r["returned"], "m3/d", "part made while the first pass runs; it joins the feed after the carbon",
        "flow x running hours of the first pass")
    put("second_pass_concentrate_drained", r["drained"], "m3/d", "part made while the first pass stands; first design had no place for it",
        "flow x idle hours of the first pass")
    put("permeate_design_day", day, "m3/d", f"first value {D('permeate_design_day'):.2f}; second pass runs all night, more make-up for the generators",
        "hourly demand of chapter 30")
    put("first_pass_run_hours_design_day", run, "h/d", f"first value {D('first_pass_run_hours_design_day'):.2f}", "permeate / 1.2 m3/h")
    lines = [f"second pass 24 h: concentrate {24 * conc:.3f} m3/d, returned {r['returned']:.3f}, drained {r['drained']:.3f}",
             f"permeate of the day {day:.3f} m3, first pass runs {run:.2f} h, idle {24 - run:.2f} h"]
    for season in ("winter", "summer"):
        tank, c2 = closed_salt(season, 24, day)
        put("second_pass_concentrate_tds_" + season, c2, "mg/L", "first value 178.1 (summer) ignores the dilution of the tank; mean of the day",
            "salt balance of the permeate tank, second pass 24 h")
        put("tank_tds_" + season, tank, "mg/L", "mean of the day; first-pass permeate diluted by returned second-pass water",
            "salt balance of the permeate tank")
        lines.append(f"  {season}: tank {tank:.1f} mg/L, second-pass concentrate {c2:.0f} mg/L")
    x = T.deficits(use, q1)
    b, rs, usable = max(x), T.reserve(use, 4), D("permeate_tank_volume") * D("tank_usable_fraction")
    cover = min(T.autonomy(use, q1, usable, h) for h in range(24))
    half = min(T.autonomy(use, q1, usable / 2, h) for h in range(24))
    put("permeate_tank_need", b + rs, "m3", f"first value {D('tank_balancing_volume') + D('tank_reserve_volume'):.2f}; usable, against 8.5",
        "balancing + 4 h reserve")
    put("permeate_tank_least_cover", cover, "h", "time to empty at the worst hour, no production, both tanks", "chapter 30, new night demand")
    put("permeate_tank_least_cover_one", half, "h", "the same with one of the two tanks", "chapter 30, new night demand")
    lines.append(f"tank: balancing {b:.3f} + reserve {rs:.3f} = {b + rs:.3f} of {usable} m3; least cover {cover:.2f} h, one tank {half:.2f} h")
    stop = 0.03e6 / (998 * constant("standard_gravity"))
    put("permeate_line_height_limit", math.floor(stop * 10) / 10, "m", "highest point above the lowest housing; back pressure at a stop at "
        "most 0.03 MPa; 0.05 MPa is a value in operation", "0.03 MPa / (density x g), rounded down")
    lines.append(f"height of 0.03 MPa of water: {stop:.2f} m")
    out("d_second_pass", lines)
    return r


# ------------------------------------------------- pretreatment, water balance
def pretreatment(second):
    lines, area = [], math.pi / 4 * FILTER_D ** 2
    wash = area * WASH
    put("carbon_volume_total", CARBON, "L", "first value 290; two beds of 170 L in both cities", "chapter 27", "assumed")
    put("filter_diameter", FILTER_D, "m", "first value one filter of 0.85; now two, washed one after the other", "chapter 27", "assumed")
    put("filter_count", FILTERS, "", "first value 1", "chapter 27", "assumed")
    put("filter_backwash_flow", wash, "m3/h", "first value 19.9 (0.85 m at 35 m/h); one 0.60 m filter at 50 m/h", "area x velocity")
    put("drain_flow_backwash_evening", wash + NIGHT_DRAIN_OTHER, "m3/h", "first value 23.6 on the evening of chapter 43; the drain "
        "carries 20 to 26", "new backwash + the other flows of that evening")
    for s, name in SITES.items():
        y = dk("first_pass_recovery", s)
        fresh = D("first_pass_permeate_flow") / y
        proc = dk("softened_water_process_design_day", s) + SOFT_MORE
        flow = fresh + proc / 16 * D("process_water_peak_factor")
        ro = second["day"] / y - second["returned"]
        soft = ro + proc
        brine = soft * dk("raw_hardness", s) / D("resin_working_capacity") * 7 / 1000
        back, first = FILTERS * wash * WASH_MIN / 60, flow * WASH_MIN / 60
        raw = soft + brine + back + first
        reg = soft * dk("raw_hardness", s) / D("resin_working_capacity") / RESIN[s]
        c_off = 60 * CARBON / 1000 / 2.0                        # recovery and permeate of "second pass off": 2.0 m3/h in both cities
        c_on = 60 * CARBON / 1000 / (fresh - second["conc"])
        # the same day at the recovery of the first winter; the backwash stays, the filters see a little more water
        y1 = y - START_LOWER
        ro1 = second["day"] / y1 - second["returned"]
        soft1 = ro1 + proc
        raw1 = soft1 * (1 + dk("raw_hardness", s) / D("resin_working_capacity") * 7 / 1000) + back + first
        reg1 = soft1 * dk("raw_hardness", s) / D("resin_working_capacity") / RESIN[s]
        c_first = 60 * CARBON / 1000 / (D("first_pass_permeate_flow") / y1 - second["conc"])
        put("resin_volume_per_vessel" + s, RESIN[s], "L", f"first value 300; two vessels, {reg:.2f} regenerations on the design day",
            "chapters 27 and 45", "assumed")
        put("carbon_contact_time_second_pass_off" + s, c_off, "min", f"first value {dk('carbon_contact_time_real', s):.1f} with 290 L; one train; recovery 0.60 in Herat and 0.50 with 1.0 m3/h in Kabul",
            "340 L / 2.0 m3/h")
        put("carbon_contact_time_first_winter" + s, c_first, "min", "no first value; one train, recovery of the first winter, second pass on",
            "340 L / (fresh feed - returned concentrate)")
        put("raw_water_design_day_first_winter" + s, raw1, "m3/d", f"first value {dk('raw_water_design_day', s):.2f}; recovery {y1:.2f}: the "
            "supply connection is asked for this one; steam test cycles of the morning (at most 1.05 m3/d) are not in it",
            "the same balance at the lower recovery")
        put("softener_regenerations_first_winter" + s, reg1, "1/d", f"first value {dk('softener_regenerations_design_day', s):.2f}",
            "hardness of the day / capacity of one vessel, first winter")
        put("carbon_contact_time_second_pass_on" + s, c_on, "min", "one train, second-pass concentrate joins after the carbon",
            "340 L / (fresh feed - returned concentrate)")
        put("filter_design_flow" + s, flow, "m3/h", "first value 5.28 in both lists; Kabul needs more feed", "fresh feed + 2.5 x mean process flow")
        put("filter_velocity" + s, flow / (FILTERS * area), "m/h", "both filters in service, guide 8 to 12", "flow / area")
        put("softened_water_design_day" + s, soft, "m3/d", f"first value {dk('softened_water_design_day', s):.2f}", "to RO + process")
        put("softener_regenerations_design_day" + s, reg, "1/d", f"first value {dk('softener_regenerations_design_day', s):.2f}",
            "hardness of the day / capacity of one vessel")
        put("softener_salt_design_day" + s, reg * RESIN[s] * D("salt_per_litre_resin"), "kg/d",
            f"first value {dk('softener_salt_design_day', s):.1f}", "regenerated resin x 0.12 kg/L")
        put("raw_water_design_day" + s, raw, "m3/d", f"first value {dk('raw_water_design_day', s):.2f}; night running, backwash at 50 m/h, "
            "first filtrate to the drain, fourth evacuation, more make-up", "softened + brine + backwash + first filtrate")
        lines += [f"{name}: to RO {ro:.2f}, process {proc:.2f}, softened {soft:.2f} m3/d; regenerations {reg:.2f}",
                  f"  brine {brine:.2f}, backwash {back:.2f}, first filtrate {first:.2f}; raw water {raw:.2f} (first"
                  f" {dk('raw_water_design_day', s):.2f})",
                  f"  carbon: {c_off:.1f} min second pass off, {c_on:.1f} on; both trains together {60 * CARBON / 1000 / fresh / 2:.1f}",
                  f"  first winter: raw water {raw1:.2f} m3/d, regenerations {reg1:.2f}, carbon {c_first:.1f} min",
                  f"  filters: {flow:.2f} m3/h, {flow / 2 / area:.1f} m/h, at night one filter {fresh / area:.1f} m/h"]
    k_start = second["conc"]
    lines += [f"backwash of one filter {wash:.1f} m3/h; in the drain with the rest {wash + NIGHT_DRAIN_OTHER:.1f}",
              f"carbon, Kabul at recovery 0.55: off {60 * .34 / (1.2 / .55):.1f}, on {60 * .34 / (1.2 / .55 - k_start):.1f} min"]
    out("e_pretreatment", lines)


# --------------------------------------------------------- energy, reliability
def energy(second, res):
    lines, run = [], second["run"]
    loop = 24 * D("rinse_loop_pump_power")
    old2 = D("second_pass_pump_power") * sum(D("second_pass_run_profile"))
    for s, name in SITES.items():
        first = dk("water_plant_energy_design_day", s)
        e1, e2 = res[s]["kw"] * run, 24 * dk("second_pass_pump_power", s)
        read2 = e2 * 0.50 / (res[s]["eta"] * MOTOR * DRIVE)
        new, high = e1 + e2 + loop, e1 + read2 + loop
        put("water_plant_energy_design_day" + s, new, "kWh/d", f"first value {first:.2f}; array 1:1:1, read efficiency of the first pump, "
            "second pass all night at 0.50", "power x hours")
        put("water_plant_energy_design_day_read_efficiency" + s, high, "kWh/d", "the same if the second pump has the efficiency of the first",
            "power x hours")
        put("electric_energy_design_day_water_change" + s, new - first, "kWh/d", "to be added to the first total of the design day for the "
            "water side alone", "revised - first water plant")
        lines += [f"{name}: first {first:.2f} kWh/d; revised first pass {e1:.2f} + second {e2:.2f} + loop {loop:.2f} = {new:.2f};"
                  f" second pump also at read efficiency {high:.2f}"]
        if not s:
            total = read("revised_steam", "electric_energy_steam_and_cycles") + new
            put("electric_energy_design_day", total, "kWh/d", "first value 762.1; steam, water plant and sterilizer cycles, second pump at 0.50",
                "revised_steam + revised water plant")
            lines.append(f"whole design day, Herat: {total:.0f} kWh, first 762.1; second pump at read efficiency {total - new + high:.0f}")
    lines.append(f"night running alone: {24 * D('second_pass_pump_power') - old2:.2f} kWh/d")
    put("first_pass_specific_energy", res[""]["kw"] / 1.2, "kWh/m3", f"first value {D('first_pass_specific_energy'):.3f}", "power / permeate")

    u, beta = 8 / 6008, D("common_cause_fraction")
    two = 1 - (1 - (u * (1 - beta)) ** 2) * (1 - beta * u)
    sterile = D("sterile_service_availability")
    better = sterile / (1 - u) * (1 - two)
    put("sterile_service_availability_second_line", better, "", f"first value {sterile:.4f} against the wanted 0.995; same groups with two "
        "pretreatment lines", "one of two lines in place of the single line; four sterilizers needed, failures only")
    lines += [f"pretreatment out: one line {8760 * u:.2f} h/a, two lines {8760 * two:.2f} h/a",
              f"sterile service {sterile:.5f} -> {better:.5f} with a second line (wanted 0.995)"]
    q = D("softened_water_process_design_day") / 16
    for h in (4, 8):
        lines.append(f"soft-water tank for {h} h: {q * h:.1f} m3 usable, {q * h / .85:.1f} nominal; saves {8760 * u * (1 - math.exp(-h / 8)):.1f} h/a")
    h = 2 / q
    lines.append(f"2 m3 usable cover {h:.1f} h and save {8760 * u * (1 - math.exp(-h / 8)):.1f} h/a")
    put("soft_water_tank_4h", 4 * q, "m3", "usable; NOT part of the revised design, only the alternative if the second line is refused",
        "4 h x mean process flow of 16 working hours")
    put("soft_water_tank_4h_saving", 8760 * u * (1 - math.exp(-.5)), "h/a", "of 11.66 h/a; a second line saves "
        f"{8760 * (u - two):.2f}", "exponential repair times, mean 8 h")
    out("f_energy_reliability", lines)


def main():
    raw_water()
    res = membranes()
    second = second_pass()
    pretreatment(second)
    energy(second, res)
    publish("revised_water", rows)
    print(f"{len(rows)} values published")


if __name__ == "__main__":
    main()
