"""Writes every number of chapter 38 to expected/ and the plot data to diagrams/data/."""
import math
import pathlib
import textwrap

import ch38_bids as B
import ch38_quality as Q
from bookdata import write_output

def write(name, lines):
    """Break the printed lines at spaces: no output line is wider than 76 columns."""
    out = []
    for s in lines:
        out += textwrap.wrap(s, 76, subsequent_indent="      ", drop_whitespace=True, replace_whitespace=False) if len(s) > 76 else [s]
    write_output(__file__, name, out)


DATA = pathlib.Path(__file__).resolve().parents[2] / "diagrams" / "data"
D = B.D


def table(name, head, rows):
    text = "".join(",".join(str(x) for x in row) + "\n" for row in [head, *rows])
    if not (DATA / name).exists() or (DATA / name).read_text(encoding="utf-8") != text:
        (DATA / name).write_text(text, encoding="utf-8", newline="\n")


def bids():
    out = [f"usable minutes of one machine {B.usable_minutes():.1f}",
           f"longest occupied time, 4 duty {B.longest_time(4):.2f} min, 5 duty {B.longest_time(5):.2f}; no margin {B.longest_time(4)/.85:.2f}",
           f"steam for the load {B.load_steam():.3f} kg, hfg {B.saturated(t=134).hfg:.1f}",
           f"jacket steam in 70 min {B.jacket_steam(70):.3f} kg",
           f"cycles a year {B.cycles_per_year():.0f}, steam {B.steam_price():.6f} USD/kg, worth {B.worth(.08, 20):.4f}"]
    for ok in (False, True):
        out.append("on one basis" if ok else "as printed on the sheets")
        for k in "ABC":
            c = B.cost(k, ok)
            out.append(f" {k} {c['minutes']} min {c['steam']:.2f} kg n={c['machines']} buy {c['purchase']} out {c['outside']}"
                       f" first {c['first']}")
            out.append("    cycle " + " ".join(f"{x:.4f}" for x in c["per_cycle"]) + f" sum {sum(c['per_cycle']):.4f}"
                       f" year {c['year']:.0f} total {c['total']:.0f}")
    f, n = B.years_to_equal(B.cost("C"), B.cost("B"), 0.08)
    out.append(f"B against C: worth factor {f:.3f}, years {n:.2f}")
    out.append(f"USD for 1 kg more steam per cycle: {B.cycles_per_year() * B.steam_price() * B.worth(.08, 20):.0f}")
    for t, m in ((56, 4), (70, 4), (70, 5)):
        e, q, c = B.day_end(t, m)
        out.append(f"schedule {t} min, {m} machines: last load out {e:.2f} h, queue {q:.1f} units, {c} loads")
    p = {"A": 407000, "C": 351000, "B": 370000}
    te = {"A": 70, "C": 78, "B": 85, "Z": 40}
    for prices in (p, dict(p, Z=280000)):
        out.append("score " + " ".join(f"{k} {v:.2f}" for k, v in B.score(prices, te).items()))
    kwh, litre = B.drying_left_out(B.OFFERS["A"])
    extra = kwh * D("electricity_price") + litre / 1000 * D("water_price")
    out.append(f"left out of sheet A: {kwh:.3f} kWh, {litre:.0f} L a cycle; present worth {extra * B.cycles_per_year() * B.worth(.08, 20):.0f}")
    out.append(f"guarantee B against the project estimate {D('steam_per_cycle'):.3f}: {12.4 / D('steam_per_cycle'):.3f}")
    write("a_bids", out)
    table("ch38-cost.csv", ["row", "buy", "outside", "run", "total"],
          [[i, *(round(v / 1000, 2) for v in (c["purchase"], c["outside"], c["total"] - c["first"], c["total"]))]
           for i, c in enumerate([B.cost("A", False), B.cost("B", False), B.cost("C", False),
                                  B.cost("A"), B.cost("B"), B.cost("C")])])
    table("ch38-years.csv", ["n", "A", "B", "C"],
          [[n, *(round(B.cost(k, years=n)["total"] / 1000, 2) for k in "ABC")] for n in range(0, 21)])


def interfaces():
    g = B.gauge_at_sea_level()
    out = [f"gauge at 134 C: sea level {g:.2f}, Herat {D('exposure_pressure_gauge'):.2f} kPa",
           f"controller at {g:.1f} kPa gauge in Herat: {D('atmospheric_pressure') + g:.2f} kPa abs, {B.true_temperature(g):.2f} C",
           f"in Kabul: {B.t_sat(D('atmospheric_pressure_kabul') + g):.2f} C",
           f"pump 58 m3/h at 60 Hz -> {58 * 50 / 60:.2f} at 50 Hz, needed {D('vacuum_pump_capacity_needed'):.2f}",
           f"evacuation {B.evacuation_time(58 * 50 / 60):.3f} min, {B.evacuation_time(58):.3f} min at 58",
           f"three evacuations: +{3 * (B.evacuation_time(58 * 50 / 60) - D('evacuation_time')):.2f} min, occupied {56 + 3 * (B.evacuation_time(58 * 50 / 60) - D('evacuation_time')):.2f}",
           f"branch at 165 kg/h: {D('steam_branch_velocity') * 165 / D('steam_branch_flow'):.2f} m/s",
           f"least diameter for 25 m/s: {D('steam_branch_inside_diameter') * math.sqrt(D('steam_branch_velocity') * 165 / D('steam_branch_flow') / 25):.2f} mm",
           f"four peaks {4 * D('steam_peak_flow_sterilizer'):.0f}, with the interval {D('steam_peak_minute'):.0f} kg/h",
           f"pairs of 7 parties {math.comb(7, 2)}",
           f"spares: mean 0.7, P(>1) {B.poisson_more_than(1, .7):.4f}, P(>2) {B.poisson_more_than(2, .7):.4f}, P(>3) {B.poisson_more_than(3, .7):.4f}",
           f"heat of one more machine {D('sterilizer_heat_loss'):.2f} kW"]
    write("b_interfaces", out)


def quality():
    t = 7.31
    need = D("chamber_wall_required")
    out = [f"flaw limit {Q.least_flaw_probability(300, .95, 14000, 600):.5f}",
           f"gain at p=0.05 {.05 * .95 * 13400:.1f}, net {.05 * .95 * 13400 - 300:.1f}",
           f"escape 0.08 with .5 .8 .1: {Q.escape(.08, [.5, .8, .1]):.5f}; without the test before the jacket {Q.escape(.08, [.5, .1]):.5f}",
           f"120 bars, 6 wrong: 10 taken {Q.pass_probability(120, 6, 10):.3f} (0.95^10 {.95 ** 10:.3f}), n for 5% {Q.sample_size(120, 6, .05)}, binomial {math.log(.05) / math.log(.95):.1f}",
           f"plate need {need:.4f}, z {(t - need) / .05:.3f}, conform {Q.phi((t - need) / .05):.3f}",
           f"allowed outside at 7.0 mm {Q.allowed_outside(7, 8):.5f}, 6.31 mm {Q.allowed_outside(6.31, 7.31):.5f}, 6.2 mm {Q.allowed_outside(6.2, 7.2):.5f}, needed {D('chamber_design_external_pressure'):.5f}",
           "with yielding (elastic stress, stress, allowed): " + "; ".join(f"{a} mm " + " ".join(f"{v:.3f}" for v in Q.allowed_with_yield(a, b)) for a, b in ((7, 8), (6.31, 7.31), (8, 8))),
           f"plate need with yielding {Q.plate_with_yield():.4f}; conform 7.31 {Q.phi((t - Q.plate_with_yield()) / .05):.3f}, 7.40 {Q.phi((7.4 - Q.plate_with_yield()) / .05):.3f}; least reading {Q.plate_with_yield() + .1:.3f}, with 0.02 {Q.plate_with_yield() + .04:.3f}, elastic {need + .04:.3f}",
           f"rule 2.5: {D('chamber_allowed_external_pressure') * (6.31 / 7) ** 2.5:.5f}",
           f"allowed outside, new plate 8 mm {Q.allowed_outside(8, 8):.4f}, 7.31 mm {Q.allowed_outside(7.31, 7.31):.4f}",
           f"PS V chamber {Q.pv_bar_litre(D('chamber_volume')):.0f} bar L, category {Q.category(3, 1000 * D('chamber_volume'))}",
           f"jacket space {Q.jacket_space() * 1000:.0f} L, {Q.pv_bar_litre(Q.jacket_space()):.0f} bar L, {Q.category(3, 1000 * Q.jacket_space())}",
           f"test pressure 1.43 PS {1.43 * D('chamber_design_pressure'):.4f} MPa, project {D('chamber_test_pressure'):.4f}, 1.25 PS {1.25 * .3:.4f}",
           f"door force at test {429 * math.pi / 4:.0f} kN, centre {D('door_deflection') * 1.43:.2f} mm",
           f"energy at 429 kPa: air {Q.energy_gas(429, D('chamber_volume')):.0f} kJ, water {Q.energy_water(429, D('chamber_volume')) * 1000:.0f} J, doors {Q.energy_doors(429) * 1000:.0f} J (corroded, hot)",
           f"new cold doors at 429 kPa: centre {Q.door_centre(429, True):.2f} mm, energy {Q.energy_doors(429, True) * 1000:.0f} J",
           f"mass of water {1000 * D('chamber_volume'):.0f} kg, steel {D('chamber_shell_mass') + D('jacket_shell_mass') + 2 * D('door_mass'):.0f} kg"]
    write("c_quality", out)


def factory():
    r = Q.factory_steam()
    out = [" ".join(f"{k} {v:.4f}" for k, v in list(r.items())[:6]), " ".join(f"{k} {v:.4f}" for k, v in list(r.items())[6:])]
    v = B.cycles_per_year() * B.steam_price() * B.worth(.08, 20)
    out += [f"worth of the excess {v * r['excess']:.0f} USD, with factor 1.25 {1.25 * v * r['excess']:.0f}",
            f"yearly {B.cycles_per_year() * B.steam_price() * r['excess']:.1f} USD",
            f"B over its life {B.cost('B')['total']:.0f} -> {B.cost('B')['total'] + v * r['excess']:.0f}",
            f"leak: 0.13 kPa/min = {Q.leak_mass(.13):.2f} g/min, 0.08 = {Q.leak_mass(.08):.2f}; Herat/sea level {D('atmospheric_pressure') / Q.ATM:.3f}"]
    s = Q.skid(1.25, 16, 0.80, 500, 0.7)
    out.append("skid " + " ".join(f"{k} {x:.4f}" for k, x in s.items()))
    parts, ur = Q.skid_uncertainty(s["ndp"], 16)
    out.append("skid uncertainty " + " ".join(f"{x:.4f}" for x in parts) + f" -> {ur:.4f}, twice {2 * ur:.4f}")
    a0 = D("membrane_water_permeability")
    w = D("first_pass_feed_pressure_winter")
    area = D("first_pass_elements") * D("membrane_element_area")
    ndp = 1200 / area / (a0 * .8 * Q.tcf(10))
    out.append(f"ratio {s['a'] / a0:.4f}; winter driving pressure {ndp:.4f} MPa, extra {ndp * (a0 / s['a'] - 1):.4f}, feed {w:.4f} -> {w + ndp * (a0 / s['a'] - 1):.4f}; tcf10 {Q.tcf(10):.4f}")
    write("d_factory", out)
    table("ch38-accept.csv", ["y", "pc"], [[round(x / 100, 2), round(Q.phi((12.4 - x / 100) / r["u"]), 5)] for x in range(1200, 1281, 2)])
    table("ch38-sample.csv", ["n", "p5", "p10"], [[n, round(Q.pass_probability(120, 6, n), 4), round(Q.pass_probability(120, 12, n), 4)] for n in range(0, 81, 2)])


def exercises():
    out = [f"1 occupied 54, 5 rooms: {B.longest_time(4):.2f}",
           f"kabul gauge {D('exposure_pressure_gauge_kabul'):.2f}; Herat setting in Kabul {B.t_sat(D('atmospheric_pressure_kabul') + D('exposure_pressure_gauge')):.2f} C",
           f"A at 65 min: {B.D("cycles_design_day") * 65 / B.usable_minutes():.3f}",
           f"C steam 12.4: total {B.cost('C')['total'] - 1.2 * B.cycles_per_year() * B.steam_price() * B.worth(.08, 20):.0f}",
           f"plate 7.40: {Q.phi((7.40 - D('chamber_wall_required')) / .05):.4f}; least reading {D('chamber_wall_required') + .1:.3f}",
           f"30 valves, 933 h: mean {30 * 933 / 40000:.3f}",
           f"sample 12 of 120 with 12 wrong {Q.pass_probability(120, 12, 12):.3f}",
           f"mean 1.4 spares: {[round(B.poisson_more_than(s, 1.4), 4) for s in range(2, 6)]}",
           f"vessel 300 L at 0.6 MPa: {6 * 300} bar L; test {1.43 * .6:.3f} MPa",
           "gas energy / (gauge pressure x volume): " + " ".join(f"{p}:{Q.energy_gas(p, 1) / p:.3f}" for p in (50, 100, 300, 600, 1000))]
    faster = 5 * 67000 + 23000
    m = 8.6 + B.load_steam() + B.jacket_steam(56)
    year = B.cycles_per_year() * (m * B.steam_price() + .19 + .1175) + 5 * 2500
    out += [f"A made faster: steam {m:.2f}, year {year:.0f}, total {faster + year * B.worth(.08, 20):.0f}",
            f"3 duty {B.longest_time(3):.1f} min; u for n=50 {math.hypot(.1581 / math.sqrt(50), .08):.4f}",
            f"scale 0.03: " + ", ".join(f"n={n} u {math.sqrt(.025 / n + .0009):.4f}" for n in (5, 6, 7))]
    write("e_exercises", out)


def revised():
    r = B.revised
    out = [f"minutes added by the revised cycle {B.extra_minutes():.2f}; limit for 5 machines {B.longest_time(5):.2f} min"]
    for k in "ABC":
        t, need, n = r(k)
        out.append(f" {k} {t:.2f} min, needs {need:.3f} -> {n}")
    five, b = B.cost_with("A", 5), B.cost("B")["total"]
    kwh, litre = B.drying_left_out(B.OFFERS["A"])
    left = (kwh * D("electricity_price") + litre / 1000 * D("water_price")) * B.cycles_per_year() * B.worth(.08, 20)
    out += [f"A with five machines {five:.0f}, B {b:.0f}, difference {b - five:.0f}, with the water and power left out {b - five - left:.0f}",
            f"A at 65 min in the revised cycle: {D('cycles_design_day') * (65 + B.extra_minutes()) / B.usable_minutes():.3f}"]
    p, d = 1000 * D("chamber_test_pressure"), D("chamber_design_external_pressure")
    vacuum = D("atmospheric_pressure") - D("pulse_low_pressure")
    out += [f"jacket test, chamber evacuated: {(p + vacuum) / 1000:.4f} MPa outside, {(p + vacuum) / 1000 / d:.3f} of the design load",
            f"steel pipe test {1.5 * B.read('revised_water', 'high_pressure_pipe_design_pressure'):.3f} MPa",
            f"supply 400 kPa abs in Herat {400 - D('atmospheric_pressure'):.1f} kPa gauge, 360: {360 - D('atmospheric_pressure'):.1f}"]
    low, second = D("pulse_low_pressure"), 1000 * 1.25 * 1.28 * D("chamber_design_pressure")
    out += [f"jacket test {q:.0f} kPa gauge: chamber open {Q.outside_in_jacket_test(q, Q.ATM) / 1000:.3f}, evacuated Herat {Q.outside_in_jacket_test(q, D('atmospheric_pressure'), low) / 1000:.3f}, sea level {Q.outside_in_jacket_test(q, Q.ATM, low) / 1000:.3f} MPa = {Q.outside_in_jacket_test(q, Q.ATM, low) / 1000 / d:.3f} of the design load"
            for q in (p, 1430 * D("chamber_design_pressure"), second)]
    out += [f"allowed on the test day, wall 7.6 mm, with yielding: {Q.allowed_with_yield(7.6, 7.6)[2]:.3f} MPa"]
    write("f_revised", out)


if __name__ == "__main__":
    revised(), bids(), interfaces(), quality(), factory(), exercises()
