"""Chapter 23: the generator itself: heat, feed water, blowdown, gas, storage, control, protection.

    python companion/ch23/ch23_generator.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, publish, write_output  # noqa: E402
import steam  # noqa: E402
import ch23_demand as D  # noqa: E402
from ch23_demand import g, table  # noqa: E402

R_GAS, M_WATER = constant("gas_constant"), constant("molar_mass_water")
LB = 0.45359237                  # kg in one pound, exact
VESSEL_STEEL = 100.0             # kg, assumed
BAND = (760.0, 800.0)            # kPa abs, on-off control, assumed
P_TRIP = 850.0                   # kPa abs, pressure limit switch, assumed
P_VALVE = 900.0                  # kPa abs, safety valve, assumed
TEST_PACK = 7.0                  # kg textile in the air-removal test pack, assumed
LEVEL_MARGIN = 25.0              # kg of water between normal level and low-level trip, assumed
ELEMENT_MASS = 6.0               # kg of metal in the heating elements, assumed


# ---- balances ---------------------------------------------------------------------------------
def blowdown(c_permeate, limit, returned, chi=1.0):
    """x = B/S from (1 + x - r) c_p = x c_b + (1 - chi) c_b; chi = 1: no droplets, no salt in the steam."""
    return ((1 - returned) * c_permeate - (1 - chi) * limit) / (limit - c_permeate)


def heat_per_kg(p, t_feed, x, chi=0.99):
    s = steam.saturated(p=p)
    hf = steam.liquid(101.325, t_feed).h
    return (steam.wet(p, chi).h - hf) + x * (s.hf - hf)


def reserve(p1, p2, water, divisor=None):
    """Steam (kg) given by hot water when the pressure falls from p1 to p2."""
    a, b = steam.saturated(p=p1), steam.saturated(p=p2)
    return water * (a.hf - b.hf) / (divisor or (a.hfg + b.hfg) / 2)


# ---- gas in the feed water: IAPWS G7-04, equation 3 ---------------------------------------------
HENRY = {"O2": (-9.44833, 4.43822, 11.42005), "N2": (-9.67578, 4.72162, 11.70585)}


def henry(gas, t):
    """Henry's constant, kPa: partial pressure / mole fraction in the liquid."""
    a, b, c = HENRY[gas]
    tr = (t + 273.15) / 647.096
    tau = 1 - tr
    return steam.p_sat(t) * math.exp(a / tr + b * tau ** 0.355 / tr + c * tr ** -0.41 * math.exp(tau))


def gas_volume(t, p_atm):
    """Air dissolved in water open to the air, mL (0 C, 101.325 kPa) per kg of water: O2, N2."""
    p_air = p_atm - steam.p_sat(t)
    n = 1000 / M_WATER
    vm = R_GAS * 273.15 / 101.325 * 1000        # mL/mol
    return [n * y * p_air / henry(k, t) * vm for k, y in (("O2", 0.21), ("N2", 0.79))]


# ---- pressure in time ----------------------------------------------------------------------------
_P = [500 + 2 * i for i in range(201)]
_H = [steam.saturated(p=p).hf for p in _P]


def p_of_h(h):
    i = max(0, min(199, int((h - _H[0]) / (_H[-1] - _H[0]) * 200)))
    while i > 0 and _H[i] > h:
        i -= 1
    while i < 199 and _H[i + 1] < h:
        i += 1
    return _P[i] + 2 * (h - _H[i]) / (_H[i + 1] - _H[i])


def pressures(flow, generators=2, water=None, band=20.0, step=0.5, dt=6.0, line=None):
    """Generator pressure for a steam demand (kg/h): M dh_f/dt = Q - S q, heater proportional in the band."""
    water = water or g("generator_water_content")
    line = g("steam_line_condensate") if line is None else line
    q_kg, q_max = g("generator_heat_per_kg"), g("generator_heat_input")
    h, out = steam.saturated(p=800).hf, []
    for s in flow:
        for _ in range(int(step * 60 / dt)):
            p = p_of_h(h)
            power = q_max * min(1.0, max(0.0, (800 - p) / band))
            h += dt * (power - (s + line) / 3600 * q_kg / generators) / water
        out.append(p_of_h(h))
    return out


def on_off(load, band=BAND):
    """Seconds off and on for one generator at a load of kg/h."""
    e = g("generator_water_content") * (steam.saturated(p=band[1]).hf - steam.saturated(p=band[0]).hf)
    out = load / 3600 * g("generator_heat_per_kg")
    q = g("generator_heat_input")
    return e / out, e / (q - out), e


def main():
    pg = g("generator_pressure")
    s = steam.saturated(p=pg)
    L = []
    # heat for one kilogram
    r = g("condensate_return_fraction")
    x = blowdown(g("first_pass_permeate_tds"), g("generator_water_tds_limit"), r)
    q = heat_per_kg(pg, g("feed_tank_temperature"), x)
    cap = g("generator_capacity")
    hf90, hf22 = steam.liquid(101.325, 90).h, steam.liquid(101.325, 22).h
    L += ["Heat for 1 kg of steam", f"  saturated 800 kPa   t {s.t:.2f} hf {s.hf:.1f} hg {s.hg:.1f} hfg {s.hfg:.1f}",
          f"  h at chi 0.99       {steam.wet(pg, .99).h:.1f}; feed 90 C {hf90:.1f}; 22 C {hf22:.1f}",
          f"  blowdown share      {x:.5f}", f"  heat per kg         {q:.1f} kJ; blowdown part {x * (s.hf - hf90):.1f}",
          f"  with feed at 22 C   {heat_per_kg(pg, 22, x):.1f} kJ",
          f"  heat input          {cap * q / 3600:.3f} kW; electric {cap * q / 3600 / .97:.3f} kW",
          f"  fuel for two        {2 * cap * q / 3600 / .85:.2f} kW"]
    # day balance
    day = D.series(g("schedule_start_minutes"))
    line = g("steam_line_condensate")
    S = sum(day) / 120 + 17 * line
    back = (g("jacket_steam_flow") * 4 + line) * 17
    feed, blow = S * (1 + x), S * x
    make = feed - back
    tank = make * (hf90 - hf22) / 3600
    e = (S * q / 3600 + tank) / .97
    L += ["", "Design day", f"  steam {S:.1f}  returned {back:.1f} ({back / S:.4f})  feed {feed:.1f}  make-up {make:.1f}  blowdown {blow:.2f} kg",
          f"  salt in {make * 28.014 / 1000:.2f} g, salt out {blow * .5:.2f} g; feed TDS {make * 28.014 / feed:.2f} mg/L",
          f"  generator heat {S * q / 3600:.1f} kWh, tank {tank:.1f} kWh, electric {e:.1f} kWh, {e / S:.4f} kWh/kg",
          f"  tank heater at 80 kg/h: {80 * (1 + x - r) * (hf90 - hf22) / 3600:.2f} kW; all make-up {80 * (1 + x) * (hf90 - hf22) / 3600:.2f} kW",
          f"  the same with three generators: {120 * (1 + x - r) * (hf90 - hf22) / 3600:.2f} and {120 * (1 + x) * (hf90 - hf22) / 3600:.2f} kW"]
    # blowdown
    L += ["", "Blowdown: limit mg/L; share with dry steam; share and solids in steam (mg/kg)", "  with chi 0.99; the same with 0.97; negative = the water never reaches the limit"]
    for c in (200, 500, 1000, 2000):
        L.append(f"  {c:5d} {blowdown(28.014, c, r):8.4f} {blowdown(28.014, c, r, .99):8.4f} {.01 * c:6.1f} {blowdown(28.014, c, r, .97):8.4f} {.03 * c:6.1f}")
    enters = (1 - r) * 28.014
    L += [f"  salt that enters per kg of steam {enters:.2f} mg; without blowdown the water settles at {enters / .01:.0f} (0.99) and {enters / .03:.0f} mg/L (0.97)",
          f"  with the designed blowdown and chi 0.99 it settles at {(1 + x - r) * 28.014 / (x + .01):.0f} mg/L; droplets take {S * .01 * (1 + x - r) * 28.014 / (x + .01) / 1000:.1f} g/d"]
    rise = S / 2 * (1 + x) * g("feed_water_tds") / 150
    L += [f"  rise without blowdown {rise:.1f} mg/L per day; days from feed to limit {(500 - 21.91) / rise:.1f}",
          f"  time constant M/B     {150 / (blow / 2):.1f} days",
          f"  softened water without membranes: x = {blowdown(g('softened_tds'), 2000, r):.3f} at 2000 mg/L, impossible at 500"]
    c_with = c_none = c_wet = g("feed_water_tds")
    trace = []
    for k in range(61):                              # days; steps of one hot hour
        trace.append((k, c_with, c_none))
        if k == 30:
            L.append(f"  after 30 days without blowdown: {c_none:.0f} mg/L with dry steam, {c_wet:.0f} with chi 0.99")
        for _ in range(17):
            salt = S / 34 * (1 + x) * g("feed_water_tds")
            c_with += (salt - S / 34 * x * c_with) / 150
            c_none += salt / 150
            c_wet += (S / 34 * (1 - r) * 28.014 - S / 34 * .01 * c_wet) / 150
    table("salt", ["day", "with", "without"], [q for q in trace if q[2] < 1000 or q[0] % 2 == 0])
    # gas
    L += ["", "Dissolved air, mL per kg: temperature, O2, N2, sum"]
    for name, pa in (("Herat", g("atmospheric_pressure")), ("Kabul", g("atmospheric_pressure_kabul"))):
        for t in (22, 60, 80, 90, 93):
            o, n = gas_volume(t, pa)
            L.append(f"  {name} {t:3d} C  p_air {pa - steam.p_sat(t):6.2f} kPa  {o:6.2f} {n:6.2f} {o + n:6.2f}")
        rho = 1 / steam.liquid(101.325, 90).v
        L.append(f"  {name} pressure head above boiling at 90 C {(pa - steam.p_sat(90)) * 1000 / rho / 9.80665:.2f} m")
    table("gas", ["t", "herat", "kabul"], [(t, sum(gas_volume(t, g("atmospheric_pressure"))),
          sum(gas_volume(t, g("atmospheric_pressure_kabul")))) for t in [20 + .5 * i for i in range(154)]
          if steam.p_sat(t) < g("atmospheric_pressure_kabul")])
    # storage
    L += ["", "Stored heat, two generators, 300 kg"]
    for p2 in (780, 729.075, 720, 650):
        L.append(f"  800 -> {p2:5.0f}: hf falls {s.hf - steam.saturated(p=p2).hf:5.2f} kJ/kg; "
                 f"{reserve(800, p2, 300):.3f} kg no feed, {reserve(800, p2, 300, q):.3f} kg with feed")
    L.append("Lowest pressure (kPa abs), 2 and 3 generators running")
    cases = [("design day", day)] + [(f"queue {d:2d} min", D.series(D.queue_starts(d))) for d in (14, 10, 9, 5)]
    cases += [("two together", D.series([600, 600])), ("four together", D.series([600] * 4))]
    for n, f in cases:
        a, b = (min(pressures(f[:1800], k)) for k in (2, 3)) if n != "design day" else (min(pressures(f, k)) for k in (2, 3))
        L.append("  %-15s %6s %6s" % (n, *("<500" if v < 500 else f"{v:.0f}" for v in (a, b))))
    base, three = pressures(day), pressures(day, 3)
    worst = pressures(D.series(D.queue_starts(10)))
    table("pressure", ["hour", "p", "three"], [((i + 1) / 120, base[i], three[i]) for i in range(1440, 1680)])
    table("queue10", ["minute", "p"], [((i + 1) / 2 - 600, worst[i]) for i in range(1200, 1420)])
    five = pressures(D.series(D.queue_starts(5)))
    table("queue5", ["minute", "p"], [((i + 1) / 2 - 600, five[i]) for i in range(1200, 1420) if five[i] >= 500])
    # control
    L += ["", "On-off control 760 to 800 kPa: load, s off, s on, switches per hour"]
    for load in (2.0, 5.29, 10, 10.58, 20, 30, 38):
        off, on, en = on_off(load)
        L.append(f"  {load:5.2f} {off:7.0f} {on:7.0f} {3600 / (off + on):6.1f}")
    L.append(f"  stored in the band {en:.0f} kJ; shortest period 4E/Q {4 * en / g('generator_heat_input'):.0f} s")
    table("onoff", ["load", "period"], [(k / 2, sum(on_off(k / 2)[:2]) / 60) for k in range(4, 78)])
    # protection
    P = g("generator_electric_power")
    v = steam.saturated(p=P_VALVE)
    up = lambda p: 150 * (steam.saturated(p=p).hf - s.hf) / g("generator_heat_input")
    L += ["", "Protection", f"  outlet closed: {up(P_TRIP):.0f} s to 850, {up(P_VALVE):.0f} s to 900 kPa",
          f"  hfg at 900 kPa {v.hfg:.1f}; steam from {P:.2f} kW: {P * 3600 / v.hfg:.1f} kg/h",
          f"  rule 3.5 lb/h per kW = {3.5 * LB:.3f} kg/h per kW: {3.5 * LB * P:.1f} kg/h; as latent heat {3600 / (3.5 * LB):.0f} kJ/kg",
          f"  latent heat at 101.325 kPa {steam.saturated(p=101.325).hfg:.1f}",
          f"  feed lost: {g('generator_heat_input') * 3600 / (steam.wet(pg, .99).h - s.hf):.1f} kg/h boils; "
          f"{LEVEL_MARGIN} kg last {LEVEL_MARGIN / (g('generator_heat_input') * 3600 / (steam.wet(pg, .99).h - s.hf)) * 60:.0f} min",
          f"  dry elements: {P / (ELEMENT_MASS * .5):.1f} K/s"]
    # morning
    h_use = g("supply_enthalpy") - steam.saturated(p=g("exposure_pressure")).hf
    c_shell = (g("chamber_shell_mass") + g("jacket_shell_mass")) * .5
    c_door = g("door_heat_capacity")
    tau = (c_shell + c_door) / (g("sterilizer_heat_loss") / 112) / 3600
    t8 = 22 + 112 * math.exp(-7 / tau)
    # before the test cycle the doors only reach the temperature with which that cycle starts (90 C):
    # heating them to 134 C here would count their heat twice
    t_d = g("door_start_temperature")
    cold = (c_shell * 112 + c_door * (t_d - 22)) / h_use
    warm = (c_shell * (134 - t8) + c_door * max(0.0, t_d - t8)) / h_use
    full = (c_shell + c_door) * (134 - t8) / h_use
    test = D.cycle(g("load_carriage_mass") * .5 + TEST_PACK * 1.4)["total"]
    pipes = g("steam_main_warm_up_condensate") + 5 * g("steam_branch_warm_up_condensate")
    keep = (4 * g("jacket_steam_flow") + line) * 7
    start = (150 * (s.hf - hf22) + VESSEL_STEEL * .5 * (s.t - 22)) / g("generator_heat_input") / 60
    L += ["", "Morning", f"  shells {c_shell:.1f} kJ/K, doors {c_door:.1f} kJ/K, time constant {tau:.1f} h, after 7 h {t8:.0f} C",
          f"  heat from 1 kg {h_use:.1f} kJ; one cold sterilizer {cold:.1f} kg; after a night {warm:.2f} kg; all metal to 134 C {full:.1f} kg",
          f"  test cycle {test:.2f} kg; pipes {pipes:.2f} kg; hold hot for 7 h {keep:.0f} kg"]
    bars = []
    for i, (n, w) in enumerate((("cold", cold), ("after a night", warm))):
        both = 4 * (w + test) + pipes
        bars.append((i + 1, *(both / (k * 40 - line - 6.564) * 60 for k in (2, 3))))
        tot = 4 * (w + test) + pipes
        L.append(f"  {n:14s} total {tot:.0f} kg; hours with 2: {tot / (80 - line - 6.564):.2f}, with 3: {tot / (120 - line - 6.564):.2f}")
    table("morning", ["case", "two", "three"], bars)
    L.append(f"  generator from 22 C: {start:.0f} min")
    # failure and size
    L += ["", "One generator left", f"  loads per hour {(40 - line - 6.564) / g('steam_per_cycle_chamber'):.2f}; "
          f"two: {(80 - line - 6.564) / g('steam_per_cycle_chamber'):.2f}",
          f"  loss of a hot standby 3 %: {.03 * P:.2f} kW, {.03 * P * 24:.1f} kWh/d; three hot {.09 * P * 24:.1f}, counted in the day {.03 / .97 * S * q / 3600:.1f}",
          "Capacity of one generator = 1.2 x quarter-hour mean / 2",
          f"  free window {D.window(day, 15):.2f} -> {D.window(day, 15) * .6:.1f} -> 40 kg/h"]
    for k in ("_low", "", "_high"):
        qq = g("steam_peak_quarter_hour" + k)
        L.append(f"  {k or '_mid':6s} {qq:.2f} -> {qq * .6:.1f} -> {math.ceil(qq * .06) * 10} kg/h")
    L += [f"HTM: 50 kW = {50 * 3600 / q:.0f} kg/h; 125 kW x 15 min = {125 * 900 / q:.1f} kg; stored if 50 kW go on {75 * 900 / q:.1f} kg",
          f"  ours: 15 min of one cycle {D.window(D.series([600], 1, jackets=False), 15) / 4:.2f} kg, mean {13.733 * q / 3600:.1f} kW",
          "Kabul", f"  gauge {800 - g('atmospheric_pressure'):.1f} -> {800 - g('atmospheric_pressure_kabul'):.1f} kPa; "
          f"blowdown {blowdown(g('first_pass_permeate_tds_kabul'), 500, r):.5f}; air density {g('atmospheric_pressure_kabul') / g('atmospheric_pressure'):.3f}"]
    out = []
    for text in L:
        out += textwrap.wrap(text, 76, initial_indent=text[:len(text) - len(text.lstrip())],
                             subsequent_indent="      ") or [""]
    write_output(__file__, "b_generator", out)
    today = dict(source="companion/ch23/ch23_generator.py", retrieved="2026-12-25", tag="computed")
    publish("ch23", {
        "queue_interval_limit": dict(value=10, unit="min", note="shortest tested whole-minute interval between starts of a full queue "
                                     "that the stored heat of two generators covers (800 to 650 kPa abs, feed running)", **today),
        "morning_steam_after_night": dict(value=round(4 * (warm + test) + pipes, 1), unit="kg", note="steam to warm four sterilizers and pipes after "
                                          "7 h without steam and to run one test cycle each; not in the design-day steam", **today),
        "generator_cold_start_time": dict(value=round(start), unit="min", note="one generator from 22 C to 800 kPa abs at full heat", **today),
        "relief_capacity_generator": dict(value=round(P * 3600 / v.hfg, 1), unit="kg/h", note="steam that all electric power can make at 900 kPa abs", **today)})


if __name__ == "__main__":
    main()
