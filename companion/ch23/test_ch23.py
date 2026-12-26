"""Chapter 23: every relation against a hand calculation, a second route or the published design numbers."""
import math

from ch23 import ch23_demand as D
from ch23 import ch23_generator as G
from ch23.ch23_demand import g
import steam

DAY = D.series(g("schedule_start_minutes"), step=1.0)        # the whole-minute clock of the design
HALF = D.series(g("schedule_start_minutes"))                  # the half-minute clock of the chapter


def near(a, b, tol=1e-3):
    return math.isclose(a, b, rel_tol=tol)


def test_cycle_against_chapter_19():
    c = D.cycle()
    for a, b in zip(c["masses"], g("steam_pulse_masses") + (g("steam_heating_mass"),)):
        assert near(a, b)
    assert near(c["q_load"] + c["q_door"], g("heat_to_load_and_doors")) and near(c["fill"], g("steam_fill_mass"))
    assert c["q_door"] > c["q_load"]
    assert abs((16726 / 2150 + 3.8) - c["total"]) < 0.5       # by hand: heat / heat per kg, plus filling


def test_design_day():
    assert near(max(DAY), g("steam_peak_minute")) and near(D.window(DAY, 15, 1.0), g("steam_peak_quarter_hour"))
    for h, x in enumerate(g("steam_hourly_profile")):
        assert abs(sum(DAY[60 * h:60 * h + 60]) / 60 - x) < 2e-3 * max(x, 1)
    assert near(sum(DAY) / 60 + 17 * g("steam_line_condensate"), g("steam_design_day"))
    # by hand: 54 cycles and four jackets
    assert near(54 * g("steam_per_cycle_chamber") + 4 * g("jacket_steam_flow") * 17, sum(DAY) / 60)
    assert near(D.shortage(DAY, 80 - g("steam_line_condensate"), 1.0), g("generator_flash_needed"))


def test_half_minute_clock():
    """By hand: the last half minute of heating (54.6 kg/h) falls into the first pulse, 72 kg/h above the net capacity."""
    m, cap = D.cycle()["masses"], 80 - g("steam_line_condensate")
    pulse, heating, jackets = m[0] * 40, m[3] * 12, 4 * g("jacket_steam_flow")
    assert near(D.shortage(HALF, cap), (pulse + jackets - cap) * 1.5 / 60 + heating * 0.5 / 60)
    assert near(max(HALF), pulse + jackets + heating)
    assert near(D.window(HALF, 1), pulse + jackets + heating / 2)
    assert near(sum(HALF) / 2, sum(DAY))
    assert math.ceil(1.2 * D.window(HALF, 15) / 2 / 10) * 10 == g("generator_capacity")
    f = D.series(D.queue_starts(14, rounds=8))
    assert near(D.shortage(f, 56), D.shortage(D.series(D.queue_starts(14)), 56))       # an endless train: no lasting growth


def test_droplets_in_the_salt_balance():
    """More salt than enters cannot leave with the steam."""
    r, c = g("condensate_return_fraction"), g("first_pass_permeate_tds")
    for limit in (200, 500, 1000, 2000):
        x = G.blowdown(c, limit, r, 0.99)
        assert near((1 + x - r) * c, x * limit + 0.01 * limit)
        assert 0 < x < G.blowdown(c, limit, r)
    assert G.blowdown(c, 1000, r, 0.97) < 0                   # settles below 1000 even without blowdown


def test_start_interval():
    """The interval is not active on the design day; a queue needs it."""
    s = g("schedule_start_minutes")
    assert min(b - a for a, b in zip(s, s[1:])) == 14 > g("start_interval")
    cap, with_feed = 80 - g("steam_line_condensate"), G.reserve(800, 650, 300, g("generator_heat_per_kg"))
    assert D.shortage(D.series(D.queue_starts(10)), cap) < with_feed < D.shortage(D.series(D.queue_starts(9)), cap)
    assert D.shortage(D.series([600] * 3), cap) > 3 * with_feed
    need = D.capacity_needed(HALF, 2.0)
    assert D.shortage(HALF, need) <= 2.0 < D.shortage(HALF, need - 0.2)


def test_generator_numbers():
    r = (4 * g("jacket_steam_flow") + g("steam_line_condensate")) * 17 / g("steam_design_day")
    assert near(r, g("condensate_return_fraction"))
    x = G.blowdown(g("first_pass_permeate_tds"), 500, r)
    assert near(x, g("blowdown_fraction"))
    assert near(G.blowdown(g("first_pass_permeate_tds_kabul"), 500, r), g("blowdown_fraction_kabul"))
    q = G.heat_per_kg(800, 90, x)
    assert near(q, g("generator_heat_per_kg")) and near(40 * q / 3600, g("generator_heat_input"))
    assert near(40 * q / 3600 / .97, g("generator_electric_power"))
    assert near(2 * 40 * q / 3600 / .85, g("fuel_alternative_heat"))
    assert near(G.reserve(800, 650, 300), g("generator_flash_reserve"))
    for k in ("_low", "", "_high"):
        assert math.ceil(g("steam_peak_quarter_hour" + k) * 1.2 / 2 / 10) * 10 == g("generator_capacity" + k)


def test_water_and_energy_of_the_day():
    s, x = g("steam_design_day"), g("blowdown_fraction")
    back = g("condensate_return_fraction") * s
    assert near(s * (1 + x), g("feed_water_design_day")) and near(s * (1 + x) - back, g("makeup_water_design_day"))
    assert near(s * x, g("blowdown_design_day"))
    # salt in = salt out: finds slips in the masses; not independent, the blowdown share comes from this balance
    assert near((s * (1 + x) - back) * g("first_pass_permeate_tds"), s * x * 500)
    tank = g("makeup_water_design_day") * (steam.liquid(101.325, 90).h - steam.liquid(101.325, 22).h) / 3600
    assert near(tank, g("feed_tank_heat_design_day"))
    e = (s * g("generator_heat_per_kg") / 3600 + tank) / .97
    assert near(e, g("steam_electric_energy_design_day")) and near(e / s, g("steam_electric_energy_per_kg"))


def test_blowdown_followed_in_time():
    """Second route: salt in the generator, hour by hour, settles at the limit."""
    c, s, x = 0.0, 23.0, g("blowdown_fraction")
    for _ in range(4000):
        c += (s * (1 + x) * g("feed_water_tds") - s * x * c) / 150
    assert near(c, 500, 3e-3)


def test_henry_table_6():
    """ln(kH / 1 GPa) of IAPWS G7-04, table 6."""
    for gas, t, want in (("N2", 300, 2.1716), ("O2", 300, 1.5024), ("N2", 400, 2.3509), ("O2", 400, 1.8832)):
        assert abs(math.log(G.henry(gas, t - 273.15) / 1e6) - want) < 2e-4


def test_pressure_model():
    """With a very narrow control band the fall of pressure must follow from the shortage alone."""
    low = min(G.pressures(HALF, band=0.5, dt=3.0))
    h = steam.saturated(p=800).hf - D.shortage(HALF, 80 - g("steam_line_condensate")) * g("generator_heat_per_kg") / 300
    assert abs(low - G.p_of_h(h)) < 3
    assert abs(G.p_of_h(steam.saturated(p=700).hf) - 700) < 0.05
    gauge = 800 - g("atmospheric_pressure")
    d2, d3 = min(G.pressures(HALF)), min(G.pressures(HALF, 3))
    assert 800 - d2 > 0.1 * gauge > 800 - d3                  # the 10 percent guide


def test_on_off():
    off, on, e = G.on_off(0.5 * g("generator_heat_input") * 3600 / g("generator_heat_per_kg"))
    assert near(off, on, 1e-6) and near(off + on, 4 * e / g("generator_heat_input"), 1e-6)


def test_rule_of_safety_valve():
    assert abs(3.5 * G.LB - 1.5876) < 1e-4
    v = steam.saturated(p=G.P_VALVE)
    assert g("generator_electric_power") * 3600 / v.hfg > 3.5 * G.LB * g("generator_electric_power")
