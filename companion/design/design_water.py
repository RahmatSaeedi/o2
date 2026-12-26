"""Pretreatment, first and second pass, tank, loops."""
import math

from design_base import GRAVITY, friction_factor, pipe, round_up, water_viscosity
from design_membrane import from_datasheet, operate
from design_site import WATER, hardness, langelier, osmotic_mpa, silica_solubility, soften

TUBES = [16.0, 22.1, 34.8, 47.5, 60.2]           # inside diameter mm, sanitary tube, recalled
LENNTECH = "lenntech.com/replacement/filmtec-bw30-4040.htm, BW30-4040, opened 2026-12-25"


def loop(b, name, words, draw, length, terminal, owner, minimum, t):
    """Ring main: supply = largest draw + return flow at the minimum velocity."""
    c = b.compute
    for d in TUBES:
        area = math.pi / 4 * (d / 1000) ** 2
        back = minimum * area * 3600
        if (draw + back) / 3600 / area <= 1.5:
            break
    q = c(f"{name}_flow", draw + back, "m3/h", f"supply flow of the {words}", "largest draw + return flow", owner)
    c(f"{name}_return_flow", back, "m3/h", f"return flow of the {words} at the largest draw", "minimum velocity x area", owner)
    c(f"{name}_inside_diameter", d, "mm", f"tube of the {words}", "smallest tube with supply velocity below 1.5 m/s", owner)
    u, re, f, dp = pipe(q * 998, 998, water_viscosity(t), d / 1000, length, 1.5e-6)
    c(f"{name}_velocity", u, "m/s", f"supply velocity of the {words}", "flow / area", owner)
    c(f"{name}_friction", dp, "kPa", f"friction of the {words} with supply flow all along (safe side)", "Darcy, smooth tube, cold water", owner)
    head = c(f"{name}_pump_head", (dp + terminal) * 1000 / 998 / GRAVITY, "m", f"head for the {words}",
             "(friction + pressure kept at the end) / (density x g)", owner)
    c(f"{name}_volume", math.pi / 4 * (d / 1000) ** 2 * length * 1000, "L", f"water in the {words}", "area x length", owner)
    eta = b["small_pump_efficiency"]
    c(f"{name}_pump_power", q / 3600 * 998 * GRAVITY * head / eta / 1000, "kW", f"electric power of the pump of the {words}",
      "flow x density x g x head / efficiency", owner)
    return q


def needs(b):
    """Demand that does not depend on the membrane plant."""
    a, c = b.assume, b.compute
    r = a("final_rinse_per_unit", dict(low=6.0, expected=10.0, high=15.0), "L/unit", "permeate for the final rinse of one unit in the washers",
          "low / expected / high band for sensitivity", 30)
    man = a("manual_rinse_water", 0.5, "m3/d", "permeate at the sinks", "round value", 30)
    c("rinse_water_design_day", b["units_design_day"] * r / 1000 + man, "m3/d", "permeate for rinsing on the design day",
      "units x rinse per unit + sinks", 30)
    arr = b["arrival_profile"]
    prof = [b["units_design_day"] * r / 1000 * arr[(h + 1) % 24] + (man / 16 if 7 <= h < 23 else 0) for h in range(24)]
    c("rinse_hourly_profile", prof, "m3/h", "rinse water in each hour 0..23", "units arriving one hour later x rinse per unit + sinks", 30)
    a("small_pump_efficiency", 0.45, "", "pump x motor efficiency of small pumps", "usual for 1 to 5 m3/h", 30)
    inst = a("rinse_peak_draw", 2.0, "m3/h", "largest short draw of the rinse loop", "two washers filling at 1 m3/h each", 30)
    lm = a("loop_minimum_velocity", 0.6, "m/s", "lowest velocity in the return line", "turbulent, limits biofilm; recalled guide value", 30)
    la = a("rinse_loop_length", 120.0, "m", "rinse loop out and back, fittings included", "same building", 30)
    a("loop_end_pressure", 200.0, "kPa gauge", "pressure kept at the last user", "washers and dialysis machines need it", 30)
    ld = a("dialysis_loop_length", 160.0, "m", "dialysis loop out and back, fittings included", "24 stations in two rooms", 31)
    tw = a("permeate_tank_temperature_winter", 15.0, "C", "permeate in the tanks and loops in winter", "tanks stand in a heated room", 30)
    loop(b, "rinse_loop", "rinse loop", inst, la, b["loop_end_pressure"], 30, lm, tw)
    loop(b, "dialysis_loop", "dialysis loop", b["dialysis_station_flow_total"], ld, b["loop_end_pressure"], 31, lm, tw)


def membranes(b, hourly_makeup, fixed=None):
    """Both passes. `fixed`: the Book of Herat; its equipment is then only moved, not resized."""
    a, c = b.assume, b.compute
    w, si = WATER[b.site], b["raw_silica"]
    tw, ts, phi = b["raw_water_temperature_winter"], b["raw_water_temperature_summer"], b["osmotic_coefficient"]
    same = (lambda key, value: fixed[key] if fixed else value)
    # element, from an opened data page
    area = b.document("membrane_element_area", 7.2, "m2", "active area of one 4040 element", LENNTECH, 28)
    q0 = b.document("membrane_test_flow", 9.1, "m3/d", "permeate of one element in the maker's test", LENNTECH, 28)
    r0 = b.document("membrane_test_rejection", 0.995, "", "salt rejection in the maker's test (2000 mg/L NaCl, 1.55 MPa, 25 C, recovery 0.15)", LENNTECH, 28)
    aw, bs = from_datasheet(area, q0, r0, 1.55, 2000.0, 0.15)
    c("membrane_water_permeability", aw, "L/(m2 h MPa)", "A_w at 25 C, new", "test flux / (test pressure - osmotic difference at the wall)", 28)
    c("membrane_salt_permeability", bs, "L/(m2 h)", "B_s at 25 C, new", "test flux x permeate salt / (wall salt - permeate salt)", 28)
    aa = a("membrane_water_ageing", 0.80, "", "A_w after years of use / new", "slow fouling; design at the end of life", 28)
    ab = a("membrane_salt_ageing", 1.5, "", "B_s after years of use / new", "slow damage; design at the end of life", 28)
    # softened feed
    leak = a("softener_leakage", 5.0, "mg/L as CaCO3", "hardness left after the softener", "well-run co-flow softener", 27)
    soft = soften(w, leak)
    stds = c("softened_tds", sum(soft.values()) + si, "mg/L", "dissolved solids of softened water",
             "raw water with Ca and Mg replaced by the same charge of Na", 27)
    pi = osmotic_mpa(soft, si, 25, phi) / stds
    c("softened_osmotic_pressure", pi * stds, "MPa", "osmotic pressure of softened water at 25 C", "as for raw water", 28)
    # recovery from silica at the membrane wall in winter
    lim = c("silica_solubility_winter", silica_solubility(tw), "mg/L", "solubility of amorphous silica at the winter temperature",
            "10^(4.52 - 731/T)", 14)
    pol = a("design_polarisation_factor", 1.10, "", "concentration at the wall / in the stream for the silica check", "element recovery near 0.14", 14)
    ymax = c("first_pass_recovery_limit", 1 - pol * si / lim, "", "highest recovery without silica scale in winter",
             "1 - polarisation x feed silica / solubility", 28)
    y = c("first_pass_recovery", math.floor(ymax * 20) / 20, "", "design recovery of the first pass", "limit rounded down to 0.05", 28)
    c("concentrate_silica", si / (1 - y), "mg/L", "silica in the concentrate", "feed silica / (1 - recovery)", 28)
    conc = dict(w)
    conc = {k: v / (1 - y) for k, v in conc.items()}
    c("concentrate_langelier_without_softener", langelier(conc, b["raw_tds"] / (1 - y), b["raw_ph"] - math.log10(1 - y), 25), "",
      "Langelier index of the concentrate if the water were NOT softened",
      "ions / (1 - recovery); pH + log10 of the concentration factor (CO2 constant)", 28)
    # second pass: feeds the dialysis loop directly
    y2 = a("second_pass_recovery", 0.85, "", "recovery of the second pass", "very clean feed, no scaling", 31)
    j2 = a("second_pass_design_flux", 25.0, "L/(m2 h)", "mean flux of the second pass", "clean feed allows more than the first pass; kept low to limit pressure", 31)
    q2 = c("second_pass_permeate_flow", same("second_pass_permeate_flow", round_up(b["dialysis_loop_flow"], 0.05)), "m3/h",
           "permeate of one second-pass unit = supply flow of the dialysis loop", "loop flow rounded up to 0.05", 31)
    n2 = c("second_pass_elements", same("second_pass_elements", int(round_up(q2 * 1000 / j2 / area, 3))), "", "elements in one second-pass unit",
           "flow / flux / element area, rounded up to a multiple of 3", 31)
    arr2 = [2, 1] if n2 >= 9 else [1, 1]
    per2 = n2 // sum(arr2)
    c("second_pass_array", arr2, "housings", "housings in stage 1 and stage 2 of the second pass", "two to one, or one to one below 9 elements", 31)
    a("second_pass_units", 2, "", "second-pass units: one duty, one standby", "dialysis must not wait for a repair", 31)
    run2 = [1.0 if 5 <= h < 22 else 0.25 for h in range(24)]
    c("second_pass_run_profile", run2, "", "share of each hour in which the second pass runs", "assumed: all day 5 to 22 h, a quarter of the time at night", 31)
    conc2 = [q2 * (1 / y2 - 1) * r for r in run2]
    c("second_pass_concentrate_design_day", sum(conc2), "m3/d", "second-pass concentrate, returned to the first-pass feed",
      "permeate x (1/recovery - 1) x running hours", 31)
    # permeate demand of the first pass
    mk = c("makeup_hourly_profile", hourly_makeup, "m3/h", "permeate for the steam generators in each hour", "steam profile scaled to the day's make-up", 30)
    lost = a("permeate_loss_fraction", 0.03, "", "flushing, sampling and leaks of the permeate system", "round value", 28)
    prof = [(mk[h] + b["rinse_hourly_profile"][h] + b["dialysis_hourly_profile"][h] + conc2[h]) * (1 + lost) for h in range(24)]
    c("permeate_hourly_demand", prof, "m3/h", "net draw from the permeate tank in each hour",
      "(make-up + rinse + dialysis draw + second-pass concentrate) x (1 + losses)", 30)
    day = c("permeate_design_day", sum(prof), "m3/d", "first-pass permeate of the design day", "sum of the hourly demand", 28)
    hrs = a("first_pass_run_hours", 18.0, "h/d", "running hours of one train on the design day", "six hours for flushing, regeneration, cleaning, catching up", 28)
    q1 = c("first_pass_permeate_flow", same("first_pass_permeate_flow", round_up(day / hrs, 0.1)), "m3/h",
           "permeate of ONE train; one train alone carries the design day", "permeate of the day / running hours, rounded up to 0.1", 28)
    a("first_pass_trains", 2, "", "equal trains; one runs, the other is standby, they change every day", "one failure must not stop the hospital", 28)
    j1 = a("first_pass_design_flux", 20.0, "L/(m2 h)", "mean flux of the first pass", "softened and filtered well water", 28)
    c("first_pass_area_needed", q1 * 1000 / j1, "m2", "membrane area of one train", "permeate / flux", 28)
    n1 = c("first_pass_elements", same("first_pass_elements", int(round_up(q1 * 1000 / j1 / area, 3))), "", "elements in one train",
           "area / element area, rounded up to a multiple of 3", 28)
    arr1, per1 = [2, 1], n1 // 3
    c("first_pass_array", arr1, "housings", "housings in stage 1 and stage 2", "two to one keeps the velocity up", 28)
    c("elements_per_housing", per1, "", "elements in one housing of the first pass", "elements / 3 housings", 28)
    c("first_pass_mean_flux", q1 * 1000 / n1 / area, "L/(m2 h)", "real mean flux", "permeate / installed area", 28)
    # quality of second-pass feed is needed for mixing: iterate once or twice
    tds2c = b.second_concentrate                      # from the last round; design_all repeats until it is steady
    fresh = q1 / y
    back2 = sum(conc2) / (day / y) * fresh                 # mean share of recycled water in the feed
    feed_tds = ((fresh - back2) * stds + back2 * tds2c) / fresh
    cold = operate(q1, y, feed_tds, tw, arr1, per1, area, aw, bs, pi, aa, ab, 0.05)
    warm = operate(q1, y, feed_tds, ts, arr1, per1, area, aw, bs, pi, aa, ab, 0.05)
    back = b["dialysis_loop_pump_head"] * 998 * GRAVITY / 1e6
    cold2 = operate(q2, y2, cold["tds"], b["permeate_tank_temperature_winter"], arr2, per2, area, aw, bs, pi, aa, ab, back)
    warm2 = operate(q2, y2, warm["tds"], ts, arr2, per2, area, aw, bs, pi, aa, ab, back)
    b.second_concentrate = warm2["concentrate_tds"]
    c("first_pass_feed_flow", fresh, "m3/h", "feed of one train without internal recycle", "permeate / recovery", 28)
    c("first_pass_concentrate_flow", cold["waste"], "m3/h", "concentrate to the drain", "feed - permeate", 28)
    c("first_pass_recycle_flow", cold["recycle"], "m3/h", "concentrate sent back to the pump suction",
      "0.70 m3/h needed in the last housing - concentrate to the drain", 28)
    c("first_pass_pump_flow", cold["feed"], "m3/h", "flow of the high-pressure pump", "feed + recycle", 29)
    c("first_pass_feed_tds", cold["feed_tds"], "mg/L", "dissolved solids at the first element (softened + second-pass concentrate + recycle)", "salt balance at the pump suction", 28)
    c("first_pass_feed_pressure_winter", cold["pressure"], "MPa gauge", "feed pressure, winter, aged membranes", "element-by-element flux law solved for the permeate flow", 28)
    c("first_pass_feed_pressure_summer", warm["pressure"], "MPa gauge", "feed pressure, summer, aged membranes", "the same at summer temperature", 28)
    c("first_pass_pressure_drop", cold["drop"], "MPa", "pressure drop feed to concentrate", "sum over the elements", 28)
    c("first_pass_flux_first_element", cold["flux_first"], "L/(m2 h)", "flux of the first element, winter", "flux law", 28)
    c("first_pass_flux_last_element", cold["flux_last"], "L/(m2 h)", "flux of the last element, winter", "flux law", 28)
    c("first_pass_permeate_tds", warm["tds"], "mg/L", "permeate salinity, summer (worst), aged membranes", "salt flux law, mixed over all elements", 28)
    c("first_pass_permeate_tds_winter", cold["tds"], "mg/L", "permeate salinity, winter", "the same at winter temperature", 28)
    c("first_pass_concentrate_tds", cold["concentrate_tds"], "mg/L", "dissolved solids of the concentrate", "salt balance", 28)
    c("first_pass_rejection_system", 1 - warm["tds"] / feed_tds, "", "salt rejection of the train, summer", "1 - permeate / fresh feed salinity", 28)
    suct = a("pump_suction_pressure", 0.20, "MPa gauge", "pressure before the high-pressure pump", "from the booster pump after the filters", 29)
    eta = a("high_pressure_pump_efficiency", 0.50, "", "pump x motor efficiency", "small multistage pump", 29)
    c("first_pass_pump_power", cold["feed"] / 3600 * (cold["pressure"] - suct) * 1000 / eta, "kW", "electric power of the high-pressure pump, winter",
      "flow x pressure rise / efficiency", 29)
    c("first_pass_specific_energy", b["first_pass_pump_power"] / q1, "kWh/m3", "energy of the high-pressure pump per m3 of permeate, winter", "power / permeate", 29)
    c("first_pass_run_hours_design_day", day / q1, "h/d", "real running hours of the duty train", "permeate of the day / train capacity", 28)
    c("second_pass_feed_flow", cold2["fresh"], "m3/h", "feed of the second pass from the permeate tank", "permeate / recovery", 31)
    c("second_pass_recycle_flow", cold2["recycle"], "m3/h", "internal recycle of the second pass", "0.70 m3/h in the last housing - concentrate", 31)
    c("second_pass_feed_pressure_winter", cold2["pressure"], "MPa gauge", "feed pressure, winter, with the loop pressure behind the membrane", "flux law", 31)
    c("second_pass_permeate_tds", warm2["tds"], "mg/L", "salinity of dialysis water, summer, by calculation only (CO2 not counted)", "salt flux law", 31)
    c("second_pass_concentrate_tds", warm2["concentrate_tds"], "mg/L", "second-pass concentrate, cleaner than raw water", "salt balance", 31)
    c("second_pass_pump_power", cold2["feed"] / 3600 * cold2["pressure"] * 1000 / eta, "kW", "electric power of the second-pass pump, winter", "flow x pressure / efficiency", 31)
    return warm["tds"]


def tank_and_pretreatment(b, fixed=None):
    a, c = b.assume, b.compute
    same = (lambda key, value: fixed[key] if fixed else value)
    prof, q1 = b["permeate_hourly_demand"], b["first_pass_permeate_flow"]
    deficit = worst = 0.0
    levels = []
    for h in list(range(24)) * 3:
        deficit = max(0.0, deficit + prof[h] - q1)
        levels.append(deficit)
        worst = max(worst, deficit)
    c("tank_deficit_profile", levels[-24:], "m3", "water missing from a full tank at the end of each hour, one train running",
      "deficit + demand - permeate, never below zero", 30)
    c("tank_balancing_volume", worst, "m3", "volume needed to follow the daily curve", "largest deficit of the hourly balance", 30)
    hrs = a("tank_reserve_hours", 4.0, "h", "time the tank must carry the hospital with no train running", "one dialysis treatment; time to change trains", 30)
    top = max(sum(prof[(h + k) % 24] for k in range(int(hrs))) for h in range(24))
    c("tank_reserve_volume", top, "m3", "reserve at the busiest hours", "largest demand of the reserve hours", 30)
    use = a("tank_usable_fraction", 0.85, "", "usable / nominal volume", "suction level and air space", 30)
    v = c("permeate_tank_volume", same("permeate_tank_volume", round_up((worst + top) / use, 1.0)), "m3", "nominal volume, in two equal tanks",
          "(balancing + reserve) / usable fraction, rounded up to 1 m3", 30)
    c("tank_turnover_time", v * use / b["permeate_design_day"] * 24, "h", "mean time water stays in the tanks", "usable volume / demand of the day", 30)
    # raw water and softened water
    feed_day = b["permeate_design_day"] / b["first_pass_recovery"]
    raw_ro = c("softened_water_to_ro_design_day", feed_day - b["second_pass_concentrate_design_day"], "m3/d", "softened water to the RO on the design day",
               "permeate / recovery - returned second-pass concentrate", 27)
    c("first_pass_concentrate_design_day", feed_day - b["permeate_design_day"], "m3/d", "concentrate to the drain on the design day", "feed - permeate", 28)
    wash = a("washer_soft_water_per_unit", 25.0, "L/unit", "softened water for pre-rinse and washing of one unit", "round value; final rinse is permeate", 27)
    proc = c("softened_water_process_design_day", (b["cycles_design_day"] * b["soft_water_per_cycle"] + b["units_design_day"] * wash) / 1000, "m3/d",
             "softened water for vacuum pumps, exhaust cooling and washers", "loads x water per cycle + units x washing water", 27)
    total = c("softened_water_design_day", raw_ro + proc, "m3/d", "all softened water", "to RO + process", 27)
    load = c("hardness_load_design_day", total * b["raw_hardness"] / 1000, "kg CaCO3/d", "hardness taken out in a day", "volume x hardness", 27)
    cap = a("resin_working_capacity", 50.0, "g CaCO3/L", "hardness taken by 1 L of resin between regenerations", "1.0 eq/L, usual for moderate salt", 27)
    vr = c("softener_resin_volume", same("softener_resin_volume", round_up(load * 1000 / cap, 50)), "L", "resin in one vessel; two vessels change over",
           "daily hardness / capacity, rounded up to 50 L: one regeneration a day", 27)
    c("softener_regenerations_design_day", load * 1000 / cap / vr, "1/d", "regenerations on the design day", "hardness of the day / capacity of one vessel", 27)
    salt = a("salt_per_litre_resin", 0.12, "kg/L", "salt for one regeneration of 1 L of resin", "usual moderate dose", 27)
    s = c("softener_salt_design_day", load * 1000 / cap * salt, "kg/d", "salt on the design day", "resin litres regenerated x dose", 27)
    del s
    reg = load / cap * 7                                       # 7 bed volumes, m3
    c("softener_waste_design_day", reg, "m3/d", "waste brine and rinse water", "regenerated resin volume x 7 bed volumes (assumed)", 27)
    pk = a("process_water_peak_factor", 2.5, "", "peak / mean flow of the softened process water in the working day", "loads and washers overlap", 27)
    qf = c("filter_design_flow", same("filter_design_flow", b["first_pass_feed_flow"] + proc / 16 * pk), "m3/h", "design flow of filter and softener",
           "feed of one train + process water / 16 h x peak factor", 27)
    vf = a("filter_velocity", 10.0, "m/h", "velocity through the multimedia filter", "usual 8 to 12", 27)
    df = c("filter_diameter", same("filter_diameter", round_up(math.sqrt(4 * qf / vf / math.pi), 0.05)), "m", "diameter of the filter", "root(4 x flow / velocity / pi), rounded up", 27)
    bw = c("filter_backwash_design_day", math.pi / 4 * df * df * 35 * 10 / 60, "m3/d", "one backwash a day", "area x 35 m/h x 10 min (assumed)", 27)
    ct = a("carbon_contact_time", 10.0, "min", "empty-bed contact time of both carbon beds together",
           "recalled guidance for dialysis water where chloramine is possible", 27)
    vc = c("carbon_volume_total", same("carbon_volume_total", round_up(b["first_pass_feed_flow"] * 1000 * ct / 60, 10)), "L", "carbon in two equal beds in series",
           "feed of one train x contact time", 27)
    c("carbon_contact_time_real", vc / 1000 / b["first_pass_feed_flow"] * 60, "min", "contact time with the installed carbon", "carbon volume / feed of one train", 27)
    c("raw_water_design_day", total + reg + bw, "m3/d", "raw water for the whole plant on the design day", "softened water + brine and rinse + backwash", 27)
    c("raw_water_per_unit_of_permeate", raw_ro / (b["permeate_design_day"] - b["second_pass_concentrate_design_day"]), "", "softened water per m3 of permeate used",
      "softened water to RO / (permeate - second-pass concentrate)", 28)
