"""Chapter 23: numbers of the worked examples, the exercises and small hand checks.

    python companion/ch23/ch23_answers.py
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import read, write_output  # noqa: E402
import steam  # noqa: E402
import ch23_demand as D  # noqa: E402
import ch23_generator as G  # noqa: E402
from ch23_demand import g  # noqa: E402


def clinic():
    q = G.heat_per_kg(500, 80, 0.05)
    s1, s2 = steam.saturated(p=500), steam.saturated(p=400)
    flow = ([62.0] * 6 + [2.0] * 34) * 3
    need = 47 * 6 / 60
    res = 60 * (s1.hf - s2.hf) / q
    return dict(q=q, h=steam.wet(500, .99).h, hf=s1.hf, feed=steam.liquid(101.325, 80).h, hf2=s2.hf, mean=sum(flow) / 120, kw=15 * q / 3600,
                need=need, need_model=D.shortage(flow, 15, 1.0), res=res, water=need * q / (s1.hf - s2.hf),
                capacity=62 - 10 * res, capacity_model=D.capacity_needed(flow, res, 1.0), kw2=(62 - 10 * res) * q / 3600)


def main():
    c = clinic()
    q, x = g("generator_heat_per_kg"), g("blowdown_fraction")
    r, line, jack = g("condensate_return_fraction"), g("steam_line_condensate"), 4 * g("jacket_steam_flow")
    x300 = G.blowdown(g("first_pass_permeate_tds"), 300, r)
    s = steam.saturated
    L = ["Example 1, clinic"] + [f"  {k:15s} {v:9.3f}" for k, v in c.items()]
    k = g("atmospheric_pressure_kabul") / g("atmospheric_pressure")
    fuel = 80 * q / 3600 / .85
    L += ["Example 2, burner", f"  Herat {fuel:.1f} kW, Kabul {fuel * k:.1f} kW, steam {80 * k:.1f} kg/h, larger by {1 / k:.3f}: {80 / k:.1f}"]
    fall = s(p=800).hf - s(p=800 - .1 * (800 - g("atmospheric_pressure"))).hf
    cap = 80 - line
    L += ["Example 3, water for a fall of 10 percent", f"  fall of h {fall:.2f} kJ/kg"]
    for n, f in (("design day", D.series(g("schedule_start_minutes"))), ("queue 10", D.series(D.queue_starts(10)))):
        L.append(f"  {n}: shortage {D.shortage(f, cap):.3f} kg, water {D.shortage(f, cap) * q / fall:.0f} kg")
    L += ["Exercises", f"  1  {G.heat_per_kg(800, 22, x) / q:.4f}; {G.heat_per_kg(800, 22, x) * 40 / 3600 / .97:.2f} kW",
          f"  2  one generator to 720 kPa {G.reserve(800, 720, 150, q):.3f} kg",
          f"  3  b {G.blowdown(10, 500, r):.4f}; at 0.02: {10 * (1 + (1 - r) / .02):.0f} mg/L",
          f"  5  load {(line + jack) / 3:.2f} kg/h: off {G.on_off((line + jack) / 3)[0]:.0f} s, on {G.on_off((line + jack) / 3)[1]:.0f} s",
          f"  6  hfg 1100 kPa {s(p=1100).hfg:.1f}: {60 * 3600 / s(p=1100).hfg:.1f} kg/h; rule {60 * 3.5 * G.LB:.1f}",
          f"  7  Herat 80 C {sum(G.gas_volume(80, g('atmospheric_pressure'))):.2f}, Kabul 80 C {sum(G.gas_volume(80, g('atmospheric_pressure_kabul'))):.2f}, "
          f"head {(g('atmospheric_pressure_kabul') - steam.p_sat(80)) * 1000 * steam.liquid(101.325, 80).v / 9.80665:.2f} m",
          f"  8  one of 60 left: {(60 - line - jack) / g('steam_per_cycle_chamber'):.2f} loads/h; busiest hour {max(g('steam_hourly_profile')) + line:.1f} kg/h",
          "     an endless train every 14 min with one 60 kg/h unit: shortage "
          f"{D.shortage(D.series(D.queue_starts(14, rounds=8)), 60 - line):.2f} kg; every 10 min "
          f"{D.shortage(D.series(D.queue_starts(10)), 60 - line):.1f}; reserve {G.reserve(800, 650, 150, q):.2f}; "
          f"mean {4 * g('steam_mean_flow_sterilizer') + line:.1f} kg/h",
          f"  9  shortage {D.shortage(D.series(D.queue_starts(8)), cap):.3f} kg, water {D.shortage(D.series(D.queue_starts(8)), cap) * q / (s(p=800).hf - s(p=650).hf):.0f} kg",
          "  11 capacity, shortage, water, given back in 40 min, kW"]
    for m in (15, 20, 30):
        need = (90 - m) * 5 / 60
        L.append(f"     {m} {need:6.2f} kg {need * c['q'] / (c['hf'] - c['hf2']):5.0f} kg {(m - 4) * 40 / 60:5.1f} kg {m * c['q'] / 3600:5.1f} kW")
    L += ["Small checks"]
    for t in (22, 90):
        L.append(f"  {t} C: P_sat {steam.p_sat(t):.2f} kPa; kH O2 {G.henry('O2', t) / 1e6:.3f}, N2 {G.henry('N2', t) / 1e6:.3f} GPa")
    L += [f"  bicarbonate 10 mg/L: {10 / 61.017:.3f} mmol, {10 / 61.017 * 22.414:.2f} mL",
          f"  softened water {g('softened_tds')} mg/L; blowdown at 2000 mg/L {G.blowdown(g('softened_tds'), 2000, r):.3f}",
          f"  carbon dioxide {g('raw_carbon_dioxide')} mg/L = {g('raw_carbon_dioxide') / 44.01 * 22.414:.2f} mL/kg",
          f"  one failed of three, 143 kg in queue 10: lowest {min(G.pressures(D.series(D.queue_starts(10))[:1800])):.0f} kPa",
          f"  one first pulse alone (starts 15 min apart or more), two units: lowest {min(G.pressures(D.series([600])[:1400])):.0f} kPa",
          "  shortage of the design day in the reserve formula: "
          f"{G.p_of_h(s(p=800).hf - D.shortage(D.series(g('schedule_start_minutes')), cap) * q / 300):.0f} kPa",
          "  water in each of two units: lowest pressure on the design day, in the 10 min queue",
          *(f"    {m} kg: {min(G.pressures(D.series(g('schedule_start_minutes')), water=m)):.1f} and "
            f"{min(G.pressures(D.series(D.queue_starts(10))[:1800], water=m)):.1f} kPa" for m in (210, 220, 290, 300)),
          f"  blowdown share at 300 mg/L {G.blowdown(g('first_pass_permeate_tds'), 300, r):.4f}",
          f"  40 kg/h with the 300 mg/L limit: {G.heat_per_kg(800, 90, x300):.1f} kJ/kg, {G.heat_per_kg(800, 90, x300) * 40 / 3600 / .97:.2f} kW",
          f"  double demand: 1.2 x {2 * g('steam_peak_quarter_hour'):.1f} / 2 = {1.2 * g('steam_peak_quarter_hour'):.1f} kg/h",
          f"  30 min without steam makes {30 * 5.4 / 60:.1f} loads wait",
          f"  condensed for load and doors {g('chamber_condensate_per_cycle') * 6009 / 16726:.2f} and {g('chamber_condensate_per_cycle') * 10717 / 16726:.2f} kg"]
    # the revised design (companion/revised_steam) beside the first one: five machines, starts 17 min apart
    def rv(key):
        return read("revised_steam", key)

    def clock(m):
        return f"{int(m + .5) // 60}:{int(m + .5) % 60:02d}"
    lost = rv("steam_line_condensate") + 5 * g("jacket_steam_flow")
    begin = [420 + rv("start_interval_cold_machine") * i for i in range(5)]
    L += ["Morning with five machines", f"  jackets and lines {lost:.2f} kg/h; left with two {80 - lost:.1f}, with three {120 - lost:.1f} kg/h"]
    for n, m in (("night", rv("morning_steam_after_night")), ("days off", rv("morning_steam_after_days_off"))):
        L.append(f"  {n:9s} {m:.1f} kg: {m / (80 - lost):.2f} h with two, {m / (120 - lost):.2f} h with three")
    L.append("  test starts      " + " ".join(clock(m) for m in begin))
    for m in (g("sterilizer_occupied_time") - g("loading_time"), rv("cycle_time")):
        L.append(f"  ready, {m:.2f} min " + " ".join(clock(b + m) for b in begin))
    out = []
    for text in L:
        while len(text) > 78:
            cut = text.rfind(" ", 0, 78)
            out.append(text[:cut])
            text = "      " + text[cut + 1:]
        out.append(text)
    write_output(__file__, "c_answers", out)


if __name__ == "__main__":
    main()
