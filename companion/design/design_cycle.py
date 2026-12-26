"""One cycle at 134 C: phases, steam from an energy balance, water and power.

Steam that enters does three things: it fills the space, it condenses on cold metal, and its
own small excess enthalpy helps. For one steam admission from p1 to p2:

    m h_in = (m2 u2 - m1 u1) + m_cond h_l + Q          m = (m2 - m1) + m_cond

The shell is held hot by the jacket, so Q is the heat taken by the load and the two doors.
"""
import math

import steam


def admission(volume, p1, p2, h_in, heat):
    """Steam (kg) in one admission: total, fill, condensed. Air left inside is ignored."""
    s1, s2 = steam.saturated(p=p1), steam.saturated(p=p2)
    m1, m2 = volume / s1.vg, volume / s2.vg
    u1, u2 = s1.hg - p1 * s1.vg, s2.hg - p2 * s2.vg
    cond = (m2 * u2 - m1 * u1 + heat - (m2 - m1) * h_in) / (h_in - s2.hf)
    return m2 - m1 + cond, m2 - m1, cond


def cycle(b):
    a, c = b.assume, b.compute
    t = b["exposure_temperature"]
    a("exposure_time", 4.0, "min", "time at 134 C. CDC gives 4 min at 132 C (prevacuum, wrapped); 134 C here is our assumption",
      "same time at a slightly higher temperature", 19)
    n = a("vacuum_pulses", 3, "", "vacuum and steam pulses before heating", "usual prevacuum pattern", 19)
    lo = a("pulse_low_pressure", 10.0, "kPa abs", "end of every evacuation", "reached by a liquid-ring pump", 19)
    hi = a("pulse_high_pressure", 150.0, "kPa abs", "end of every steam pulse", "above atmosphere, below exposure", 19)
    minutes = dict(evacuation=2.5, pulse=1.5, heating=5.0, exhaust=3.0, drying=20.0, air=2.0, loading=10.0)
    words = dict(evacuation="one evacuation of a pulse", pulse="one steam pulse", heating="heating to 134 C after the pulses",
                 exhaust="release of steam to 10 kPa abs", drying="drying under vacuum", air="filtered air back to atmosphere",
                 loading="unloading, loading and closing doors")
    for k, v in minutes.items():
        a(k + "_time", v, "min", words[k], "teaching pattern of a wrapped-instrument cycle", 19)
    total = c("cycle_time", n * (2.5 + 1.5) + 5 + b["exposure_time"] + 3 + 20 + 2, "min", "door closed to door open",
              "sum of all phases", 19)
    c("sterilizer_occupied_time", total + 10, "min", "time one load occupies a sterilizer", "cycle time + loading time", 19)
    c("ideal_air_dilution", (lo / hi) ** n, "", "air left / air at start, if mixing were perfect",
      "(low / high pressure) ^ pulses, first drop counted from high pressure", 19)
    inst = a("load_steel_per_unit", dict(low=4.0, expected=6.0, high=12.0), "kg/unit", "instruments and trays in one unit",
             "mean set; heaviest sets in the high case", 19)
    tex = a("load_textile_per_unit", 1.0, "kg/unit", "wrapping and textile in one unit", "round value", 19)
    car = a("load_carriage_mass", 30.0, "kg", "steel carriage that goes in with the load", "round value", 19)
    cs = a("steel_heat_capacity", 0.50, "kJ/(kg K)", "stainless steel", "recalled", 5)
    ct = a("textile_heat_capacity", 1.4, "kJ/(kg K)", "dry textile and paper", "recalled", 5)
    m = b["chamber_units"]
    c("load_mass", m * (inst + tex) + car, "kg", "full load with carriage", "units x (steel + textile) + carriage", 19)
    c_load = c("load_heat_capacity", (m * inst + car) * cs + m * tex * ct, "kJ/K", "heat to warm the load by 1 K",
               "sum of mass x heat capacity", 19)
    c_door = c("door_heat_capacity", 2 * b["door_mass"] * cs, "kJ/K", "heat to warm the two doors by 1 K",
               "2 x door mass x heat capacity", 19)
    t0 = b["room_temperature"]
    td0 = a("door_start_temperature", 90.0, "C", "doors at the start: cooled while open", "between room and jacket temperature", 19)
    app = a("pulse_approach_fraction", 0.70, "", "share of the gap to the steam temperature that the load closes in one pulse",
            "90 s is short for wrapped sets", 19)
    keep = a("retained_condensate_fraction", 0.20, "", "share of the condensate that stays on the load and boils off under vacuum",
             "the rest runs to the drain", 19)
    ps = a("sterilizer_supply_pressure", 400.0, "kPa abs", "steam at the sterilizer after the reducing valve",
           "about 100 kPa above the chamber", 25)
    chi = a("supply_dryness", 0.97, "", "dryness fraction at the sterilizer",
            "the minimum that CDC names (data/constants.yml)", 24)
    h = c("supply_enthalpy", steam.wet(ps, chi).h, "kJ/kg", "enthalpy of the steam at the sterilizer",
          "wet steam at the supply pressure and dryness", 19)
    pe, v = b["exposure_pressure"], b["chamber_volume"]
    tl, tdoor, profile, dry_heat = t0, td0, [], 0.0
    masses, fill, cond_all, q_all, exhaust = [], 0.0, 0.0, 0.0, 0.0
    steps = [(hi, app)] * n + [(pe, 1.0)]
    p1, temps = lo, []
    for k, (p2, share) in enumerate(steps):
        ts = steam.t_sat(p2)
        dl, dd = share * (ts - tl), share * (ts - tdoor)
        q = c_load * dl + c_door * dd
        tl, tdoor = tl + dl, tdoor + dd
        temps.append(tl)
        mt, mf, mc = admission(v, p1, p2, h, q)
        masses.append(mt), profile.append(q)
        q_all += q
        fill += mf
        cond_all += mc
        # evacuation: the retained condensate boils off and cools load and doors
        gone = keep * mc
        cool = gone * steam.saturated(p=p2).hfg
        exhaust += mf + gone
        if k < n:
            drop = cool / (c_load + c_door)
            tl, tdoor = tl - drop, tdoor - drop
    c("steam_pulse_masses", masses[:n], "kg", "steam of each vacuum pulse", "energy balance of each admission", 19)
    c("load_temperature_after_admissions", temps, "C", "mean load temperature after each pulse and after heating",
      "approach fraction of the gap to saturation; cooling by re-boiling between pulses", 19)
    c("steam_heating_mass", masses[n], "kg", "steam to heat from the last vacuum to 134 C", "energy balance", 19)
    c("heat_to_load_and_doors", q_all, "kJ", "heat given to load and doors in all admissions (re-warming counted)",
      "sum of heat capacity x temperature rise", 19)
    c("steam_fill_mass", fill, "kg", "part of the steam that only fills the space", "volume x density difference, all admissions", 19)
    c("chamber_condensate_per_cycle", cond_all, "kg", "steam condensed in the chamber in one cycle", "energy balance", 19)
    # jacket and shell losses to the room
    ha = a("outside_film_coefficient", 10.0, "W/(m2 K)", "air film and radiation outside insulation", "usual still-air value", 5)
    ki = a("insulation_conductivity", 0.045, "W/(m K)", "mineral wool", "recalled", 5)
    ti = a("jacket_insulation_thickness", 50.0, "mm", "insulation around the jacket", "usual thickness", 19)
    ud = a("door_loss_coefficient", 3.0, "W/(m2 K)", "overall heat-transfer coefficient of a door", "thin cover panel", 19)
    r1 = (b["jacket_inside_diameter"] + 2 * b["jacket_wall_nominal"]) / 2000
    r2 = r1 + ti / 1000
    lz = b["chamber_inside_length"] / 1000
    cyl = (t - t0) / (math.log(r2 / r1) / (2 * math.pi * ki * lz) + 1 / (ha * 2 * math.pi * r2 * lz))
    area = 2 * math.pi / 4 * (b["door_gasket_diameter"] / 1000) ** 2
    loss = c("sterilizer_heat_loss", (cyl + ud * area * (t - t0)) / 1000, "kW", "heat lost to the room by one hot sterilizer",
             "cylinder wall with insulation + two doors", 19)
    sj = steam.saturated(p=pe)
    js = c("jacket_steam_flow", loss * 3600 / (h - sj.hf), "kg/h", "steady steam of one hot jacket",
           "heat loss / (supply enthalpy - condensate enthalpy)", 19)
    c("steam_exposure_mass", js * b["exposure_time"] / 60, "kg", "steam used while holding 134 C (losses only)",
           "loss flow x exposure time; already contained in the jacket steam", 19)
    ch = c("steam_per_cycle_chamber", sum(masses), "kg", "steam to the chamber in one cycle", "pulses + heating", 19)
    c("steam_per_cycle", ch + js * (total + 10) / 60, "kg", "all steam of one cycle, jacket included",
      "chamber steam + jacket flow x occupied time", 19)
    c("steam_per_unit", b["steam_per_cycle"] / m, "kg/unit", "steam for one unit, full load", "steam per cycle / units", 19)
    c("steam_peak_flow_sterilizer", max(max(x / 1.5 for x in masses[:n]), masses[n] / 5) * 60 + js, "kg/h",
      "highest flow to one sterilizer, averaged over one phase", "largest phase steam / its time + jacket", 19)
    c("steam_mean_flow_sterilizer", b["steam_per_cycle"] / (total + 10) * 60, "kg/h", "mean flow of one busy sterilizer",
      "steam per cycle / occupied time", 19)
    # vacuum pump, its water, and cooling of exhaust and drains
    run = c("vacuum_pump_time_per_cycle", n * 2.5 + 3 + 20, "min", "time the vacuum pump runs in one cycle",
            "evacuations + exhaust + drying", 19)
    c("vacuum_pump_capacity_needed", v * math.log(b["atmospheric_pressure"] / lo) / 2.5 * 60, "m3/h",
      "suction volume flow for the first evacuation", "volume x ln(atmosphere / low pressure) / time", 21)
    seal = a("vacuum_pump_fresh_water", 5.0, "L/min", "fresh softened water to the liquid-ring pump",
             "most of the seal water is recirculated", 21)
    a("vacuum_pump_power", 3.0, "kW", "electric power of the vacuum pump", "usual for about 60 m3/h", 21)
    sw = c("vacuum_pump_water_per_cycle", seal * run, "L", "seal water of one cycle", "fresh water flow x running time", 19)
    wc, wh = b["raw_water_temperature_summer"], a("drain_temperature_limit", 60.0, "C", "hottest water allowed to the drain", "usual limit for plastic drains", 21)
    out = steam.saturated(p=hi)               # exhaust and drains leave near the pulse pressure
    heat = exhaust * (out.hg - 4.186 * wh) + (cond_all - (exhaust - fill)) * (out.hf - 4.186 * wh)
    c("chamber_exhaust_steam_per_cycle", exhaust, "kg", "steam and re-boiled condensate that leave as vapour",
      "fill steam + retained condensate", 19)
    cw = c("exhaust_cooling_water_per_cycle", heat / (4.186 * (wh - wc)), "L", "water to condense exhaust and cool drains",
           "heat above the drain limit / (4.186 x warming of the water), summer", 19)
    c("soft_water_per_cycle", sw + cw, "L", "softened water of one cycle", "seal water + cooling water", 19)
    c("electric_energy_per_cycle", 3.0 * run / 60 + 0.5 * total / 60, "kWh", "vacuum pump and controls in one cycle",
      "pump power x running time + 0.5 kW x cycle time", 19)
    return masses


def cycle_minutes(b):
    """Steam flow (kg/h) to the chamber for every minute of the occupied time, minute 0 = loading starts."""
    step = 0.5
    series = [0.0] * 20                                       # 10 min loading
    for m in b["steam_pulse_masses"]:
        series += [0.0] * 5 + [m / 1.5 * 60] * 3
    series += [b["steam_heating_mass"] / 5 * 60] * 10
    series += [0.0] * int(round((b["sterilizer_occupied_time"] - len(series) * step) / step))
    return [(series[i] + series[i + 1]) / 2 for i in range(0, len(series), 2)]
