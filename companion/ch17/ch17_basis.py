"""Chapter 17: numbers of the design basis: requirement and test, margins, services, water
balance, failure times, equal exposures. Project values are read by name from companion/design.
"""
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from bookdata import constant, read, write_output            # noqa: E402
from ch17_site import HERAT, KABUL, air_density, pressure    # noqa: E402


def d(key):
    return read("design", key)


def temperature_factor(t):
    """Permeability at t over that at 25 C (maker's formula)."""
    k = constant("filmtec_tcf_above_25c") if t >= 25 else constant("filmtec_tcf_below_25c")
    return math.exp(k * (1 / 298 - 1 / (273 + t)))


# ---- requirement and test --------------------------------------------------
def test_pressure(dp_design, t_design, age, t_test, u_rel):
    """Highest net driving pressure (MPa) that new membranes may need at t_test for the REQUIRED flow, and
    the highest reading that proves it. The flow is the normal one, so pump and feed are enough."""
    highest = dp_design * temperature_factor(t_design) * age / temperature_factor(t_test)
    return highest, highest * (1 - 2 * u_rel)


def driving_pressure(t, age=1.0):
    """Net driving pressure (MPa) of one train at the normal flow."""
    flux = d("first_pass_permeate_flow") * 1000 / (d("first_pass_elements") * d("membrane_element_area"))
    return flux / (d("membrane_water_permeability") * temperature_factor(t) * age)


def relative_uncertainty(flow, kelvin, pressure_part, t):
    """Of flow / (driving pressure x F_T): the thermometer enters with k / T^2 per degree."""
    slope = constant("filmtec_tcf_below_25c") / (273 + t) ** 2
    return math.sqrt(flow ** 2 + (slope * kelvin) ** 2 + pressure_part ** 2), slope


def wall_concentration():
    """mg/L beside the membrane, mean over the permeate made: 1.1 c_f (q_f/V_p) ln(q_f/q_c)."""
    qf, vp = d("first_pass_pump_flow"), d("first_pass_permeate_flow")
    return 1.1 * d("first_pass_feed_tds") * qf / vp * math.log(qf / (qf - vp))


def lethality(t, minutes):
    return minutes * 10 ** ((t - constant("lethality_reference_temperature")) / constant("lethality_reference_z_value"))


# ---- margins ---------------------------------------------------------------
BAND = {"elective_cases_per_room": (3, 4, 5), "emergency_cases_per_day": (8, 10, 14), "units_per_case": (2, 2.5, 3),
        "workload_growth_rate": (.01, .02, .03), "peak_day_factor": (1.15, 1.25, 1.35)}


def design_units(**change):
    v = {k: b[1] for k, b in BAND.items()} | change
    cases = d("elective_rooms") * v["elective_cases_per_room"] + v["emergency_cases_per_day"]
    day = cases * v["units_per_case"] + d("units_wards_per_day") + d("other_units_per_day")
    return (day * (1 + v["workload_growth_rate"]) ** d("workload_growth_years") * v["peak_day_factor"]
            * (1 + d("emergency_reserve_fraction")))


def swings():
    """Design-day units with one input low, high; then all together and as root of squares."""
    base = design_units()
    one = {k: (design_units(**{k: b[0]}), design_units(**{k: b[2]})) for k, b in BAND.items()}
    down = math.sqrt(sum((base - lo) ** 2 for lo, _ in one.values()))
    up = math.sqrt(sum((hi - base) ** 2 for _, hi in one.values()))
    return base, one, base - down, base + up


def years_to_full(capacity, today, growth):
    return math.log(capacity / today) / math.log(1 + growth)


# ---- failures --------------------------------------------------------------
def proof_time(mtbf, confidence):
    return -mtbf * math.log(1 - confidence)


# ---- services --------------------------------------------------------------
def cooling_per_load():
    """kJ that one load, and the two doors, give to the room between two cycles (upper limits)."""
    return (d("load_heat_capacity") * (d("exposure_temperature") - d("room_temperature")),
            d("door_heat_capacity") * (d("exposure_temperature") - d("door_start_temperature")))


def busiest_hour():
    """kW in the sterile service when all four duty machines run back to back; and the loads in that hour."""
    loads = d("sterilizers_duty") * 60 / d("sterilizer_occupied_time")
    return sum(heat_to_rooms()[0][:2]) + loads * sum(cooling_per_load()) / 3600, loads


def door_cooling_in_air(minutes=10, film=10.0):
    """K that a bare door (both faces, film coefficient in W/(m2 K)) loses in still air."""
    area = 4 * math.pi / 4 * (d("door_gasket_diameter") / 1000 + 0.05) ** 2          # two doors, two faces
    tau = d("door_heat_capacity") * 1000 / (film * area)
    return (d("exposure_temperature") - d("room_temperature")) * (1 - math.exp(-minutes * 60 / tau)), tau / 60


def heat_to_rooms():
    """kW. Sterile service: machines, branches, cooling loads, cooling doors (mean of 16 h, upper limits).
    Plant room: generators, main, pumps."""
    hours = d("sterilizer_day_end") - d("sterilizer_day_start")
    per_second = d("cycles_design_day") / (hours * 3600)
    n = d("sterilizers_total")
    csd = [n * d("sterilizer_heat_loss"), n * d("steam_branch_length") * d("steam_branch_heat_loss_per_metre") / 1000,
           *(q * per_second for q in cooling_per_load())]
    pumps = d("first_pass_pump_power") + d("second_pass_pump_power") + d("rinse_loop_pump_power")
    plant = [d("generator_total_running_power") * (1 - d("generator_electric_efficiency")),
             d("steam_main_length") * d("steam_main_heat_loss_per_metre") / 1000, pumps]
    return csd, plant


def air_flow(kw, height, warm_by, t):
    """m3/h of air that carries kw away when it warms by warm_by."""
    return kw / (air_density(pressure(height), t) * 1.006 * warm_by) * 3600


def electric_peak():
    n = d("sterilizers_duty")
    tank = d("feed_tank_heat_design_day") / d("generator_electric_efficiency") / (d("sterilizer_day_end") - d("sterilizer_day_start"))
    return {"steam generators": d("generator_total_running_power"), "feed tank": tank, "vacuum pumps": n * d("vacuum_pump_power"),
            "controls 0.5 kW each": n * 0.5, "first pass": d("first_pass_pump_power"), "second pass": d("second_pass_pump_power"),
            "rinse loop": d("rinse_loop_pump_power")}


def water_balance(s=""):
    """m3/d over the boundary on the design day: what comes in, what leaves by each path.

    The raw water of the design IS the sum of these streams, so closing only shows that no stream is
    forgotten or counted twice. The loss is taken from its definition (3 % of the permeate used)."""
    def g(k):
        try:
            return d(k + s)
        except KeyError:
            return d(k)
    net = (g("makeup_water_design_day") / 1000 + d("rinse_water_design_day") + d("dialysis_water_design_day")
           + d("second_pass_concentrate_design_day"))
    loss = d("permeate_loss_fraction") * net
    out = {"process": g("softened_water_process_design_day"), "dialysis": d("dialysis_water_design_day"),
           "concentrate": g("first_pass_concentrate_design_day"), "rinse": d("rinse_water_design_day"),
           "backwash": d("filter_backwash_design_day"), "softener": g("softener_waste_design_day"),
           "steam": g("makeup_water_design_day") / 1000, "loss": loss}
    return g("raw_water_design_day"), out


def lines_requirement():
    q = d("permeate_design_day")
    f10, f26 = temperature_factor(10), temperature_factor(26)
    age = d("membrane_water_ageing")
    out = [f"factor at 8, 10, 18, 22, 26 C: " + " ".join(f"{temperature_factor(t):.4f}" for t in (8, 10, 18, 22, 26)),
           f"20 m3/d at 25 C, new: at 10 C {20 * f10:.2f}, aged too {20 * f10 * age:.2f}; at 26 C new {20 * f26:.2f}",
           f"size at 25 C, new, for {q:.3f} m3/d: {q / (f10 * age):.2f} m3/d, ratio {1 / (f10 * age):.3f}",
           f"one train: {d('first_pass_permeate_flow') * 24:.1f} m3 in 24 h, {q / d('first_pass_permeate_flow'):.2f} h for the design day",
           f"nine elements in the maker's test: {9 * d('membrane_test_flow'):.1f} m3/d"]
    design = driving_pressure(10, age)
    u, slope = relative_uncertainty(.02, .5, .02, 22)
    highest, reading = test_pressure(design, 10, age, 22, u)
    winter = 0.68 * temperature_factor(22) / (f10 * age)
    out += [f"driving pressure at 1.2 m3/h, 10 C, aged: {design:.4f} MPa",
            f"test at 22 C, new, 1.2 m3/h: highest {highest:.4f} MPa; u: slope {slope:.4f} per C, u_r {u:.4f}, 1-2u {1 - 2 * u:.4f}",
            f"  highest reading {reading:.4f} MPa; the nine new elements need {driving_pressure(22):.4f} MPa",
            f"  reserve asked of the maker: {1 / (1 - 2 * u) - 1:.4f}, driving pressure {design / (1 - 2 * u):.4f} MPa (+{design / (1 - 2 * u) - design:.4f})",
            f"  0.68 MPa read at 22 C means {winter:.4f} MPa in winter, aged; at {design:.3f} MPa it gives {1.2 * design / winter:.3f} m3/h",
            f"concentration at the wall {wall_concentration():.1f} mg/L, osmotic {wall_concentration() * d('softened_osmotic_pressure') / d('softened_tds'):.4f} MPa"]
    for t, m in ((134, 3), (132, 4), (132, 3), (134, 4), (121, 15), (121, 30)):
        out.append(f"{t} C for {m} min: {lethality(t, m):.2f} min at 121.1 C")
    return out


def lines_margins():
    base, one, low, high = swings()
    out = [f"design-day units {base:.2f}; chain {d('workload_growth_factor'):.4f} x {d('peak_day_factor')} x 1.1 = {base / d('units_per_day'):.4f}"]
    for k, (lo, hi) in one.items():
        out.append(f"  {k:26s} {lo:8.2f} {hi:8.2f}")
    out += [f"root of squares {low:.1f} to {high:.1f}; all together {d('units_design_day_low')} to {d('units_design_day_high')}",
            f"three hidden margins of 20 %: {1.2 ** 3:.3f} -> {base * 1.2 ** 3:.1f} units, "
            f"{base * 1.728 / d('units_per_cycle') / d('cycles_per_sterilizer_day'):.2f} sterilizers",
            f"loads {base / d('units_per_cycle'):.2f}, machines {54 / d('cycles_per_sterilizer_day'):.3f}"]
    cap = d("sterilizers_duty") * d("cycles_per_sterilizer_day") * d("units_per_cycle")
    today = base / d("workload_growth_factor")
    out += [f"capacity {cap:.1f} units/d, design day at opening {today:.2f}"]
    for g in (.01, .02, .03):
        out.append(f"  growth {g:.2f}: full after {years_to_full(cap, today, g):.1f} years; need at 20 years "
                   f"{today * (1 + g) ** 20 / d('units_per_cycle') / d('cycles_per_sterilizer_day'):.2f} machines")
    one_day = d("first_pass_permeate_flow") * 24
    busy = d("units_per_day") / d("units_per_cycle") * d("sterilizer_occupied_time") / 60 / (d("sterilizers_total") * 16)
    out.append(f"mean day of the first year: five machines are busy {100 * busy:.1f} % of 16 h")
    out.append(f"units today ({d('elective_rooms')} x 4 + 10) x 2.5 + {d('units_wards_per_day')} + {d('other_units_per_day')} = {(14 * 4 + 10) * 2.5 + 54}")
    out.append(f"one train 24 h {one_day:.1f} / {d('permeate_design_day')} = {one_day / d('permeate_design_day'):.3f}")
    return out


def lines_services():
    csd, plant = heat_to_rooms()
    out = ["sterile service kW: " + " ".join(f"{x:.3f}" for x in csd) + f" = {sum(csd):.2f}",
           "plant room kW: " + " ".join(f"{x:.3f}" for x in plant) + f" = {sum(plant):.2f}"]
    for name, h in (("Herat", HERAT), ("Kabul", KABUL), ("sea level", 0)):
        out.append(f"  air for the sterile service in {name}, 14 -> 22 C: {air_flow(sum(csd), h, 8, 18):.0f} m3/h, "
                   f"density {air_density(pressure(h), 18):.4f}")
    e = electric_peak()
    out += [f"  {k:22s} {v:7.2f} kW" for k, v in e.items()]
    out += [f"sum {sum(e.values()):.2f} kW; mean of the design day {d('electric_energy_design_day') / 24:.2f} kW"]
    hot, loads = busiest_hour()
    out.append(f"busiest hour: {loads:.3f} loads, heat of load and doors {cooling_per_load()[0]:.0f} {cooling_per_load()[1]:.0f} kJ, room {hot:.2f} kW")
    for name, h in (("Herat", HERAT), ("Kabul", KABUL)):
        out.append(f"  air in the busiest hour in {name}: {air_flow(hot, h, 8, 18):.0f} m3/h")
    out.append("a bare door in still air loses {:.1f} K in 10 min; time constant {:.0f} min".format(*door_cooling_in_air()))
    q = d("raw_water_design_day")
    out += [f"raw water {q:.3f} m3/d, mean {q / 24:.3f} m3/h; supply 12 h a day: tank {q * 12 / 24:.1f} m3, inflow {q / 12:.2f} m3/h"]
    area = math.pi / 4 * d("filter_diameter") ** 2
    out += [f"backwash 35 m/h x {area:.4f} m2 = {35 * area:.2f} m3/h for 10 min, {35 * area / (q / 24):.1f} x mean flow"]
    metal = d("chamber_shell_mass") + d("jacket_shell_mass") + 2 * d("door_mass")
    out += [f"sterilizer metal {metal:.0f} kg, water of the pressure test {d('chamber_volume') * 998:.0f} kg",
            f"tank water 2 m high: {998 * 9.80665 * 2 / 1000:.2f} kPa"]
    for name, s in (("Herat", ""), ("Kabul", "_kabul")):
        q, w = water_balance(s)
        out.append(f"{name}: in {q:.3f}, out {sum(w.values()):.3f} m3/d")
        out += [f"  {k:14s} {v:8.3f}" for k, v in w.items()]
    salt = d("raw_water_design_day") * d("raw_tds") / 1000
    regen = d("softener_salt_design_day")
    out.append(f"salt: raw {salt:.2f} + softener {regen:.2f} kg/d -> {(salt + regen) / d('raw_water_design_day') * 1000:.0f} mg/L in the drain")
    out.append(f"dialysate salt at 9 g/L: {72 * .12 * 9:.1f} kg/d")
    return out


def lines_failures():
    out = []
    for k in ("sterile_service_availability", "dialysis_water_availability"):
        a = d(k)
        out.append(f"{k}: {a:.5f} -> {(1 - a) * 8760:.1f} h in 8760 h, {(1 - a) * 350 * 16:.1f} h in 5600 h")
    for k in ("first_pass_mtbf", "sterilizer_mtbf"):
        m = d(k)
        h = d("first_pass_run_hours_design_day")
        if k == "first_pass_mtbf":
            out.append(f"at {h:.2f} h a day: 30 d are {30 * h:.0f} h and prove {1 - math.exp(-30 * h / m):.3f}; 90 % needs {proof_time(m, .9) / h:.0f} d")
        out.append(f"{k} {m:.0f} h: no failure in {proof_time(m, .9):.0f} h ({proof_time(m, .9) / 24:.0f} d) proves 90 %; "
                   f"30 d prove {1 - math.exp(-720 / m):.3f}")
    out.append(f"five sterilizers together: {proof_time(d('sterilizer_mtbf'), .9) / 5:.0f} h; factors {proof_time(1, .9):.3f} {proof_time(1, .95):.3f}")
    down = 1 - d("sterile_service_availability")
    out.append(f"share of 'fewer than four sterilizers' in the lost time: {(1 - d('sterilizer_group_availability')) / down:.3f}")
    u = d("sterilizer_mttr") / (d("sterilizer_mtbf") + d("sterilizer_mttr"))
    own, common = u * (1 - d("common_cause_fraction")), u * d("common_cause_fraction")
    out.append(f"  of the lost time: exactly three of five work {10 * own ** 2 * (1 - own) ** 3 / down:.2f}; common cause, none works "
               f"{common / down:.2f}; pretreatment {(1 - d('pretreatment_group_availability')) / down:.2f}")
    out.append(f"first pass alone {d('first_pass_mtbf') / (d('first_pass_mtbf') + d('first_pass_mttr')):.5f}")
    return out


if __name__ == "__main__":
    for name, f in (("ch17_requirement", lines_requirement), ("ch17_margins", lines_margins),
                    ("ch17_services", lines_services), ("ch17_failures", lines_failures)):
        print("---", name)
        write_output(__file__, name, [part for s in f() for part in ([s] if len(s) <= 78 else [s[:77], "  " + s[77:]])])
