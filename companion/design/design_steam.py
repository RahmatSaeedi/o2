"""Steam generator, feed water, blowdown, main and branch pipes."""
import math

import steam
from design_base import pipe, round_up

# nominal size: (inside, outside diameter) mm, stainless pipe schedule 10S, recalled
PIPES = {"DN15": (17.1, 21.3), "DN20": (22.5, 26.7), "DN25": (27.9, 33.4), "DN32": (36.7, 42.2),
         "DN40": (42.8, 48.3), "DN50": (54.8, 60.3), "DN65": (66.9, 73.0)}
MU_STEAM = 1.45e-5            # Pa s near 170 C, recalled


def size(flow, rho, limit):
    """Smallest pipe in which the velocity stays below the limit."""
    for name, (di, do) in PIPES.items():
        if flow / 3600 / rho / (math.pi / 4 * (di / 1000) ** 2) <= limit:
            return name, di, do
    raise ValueError("pipe table too short")


def line_loss(di, do, insulation, t, room, k, h):
    """Heat loss of an insulated pipe, W/m."""
    r1, r2 = do / 2000, do / 2000 + insulation / 1000
    return 2 * math.pi * (t - room) / (math.log(r2 / r1) / k + 1 / (h * r2))


def network(b):
    """Main and branch pipes. Returns the steam that condenses in all lines, kg/h."""
    a, c = b.assume, b.compute
    pg = b["generator_pressure"]
    s = steam.saturated(p=pg)
    limit = a("steam_velocity_limit", 25.0, "m/s", "highest velocity in steam pipes", "usual rule for saturated steam: noise and erosion", 25)
    lm = a("steam_main_length", 40.0, "m", "generator to sterile service, with 30 percent for fittings", "plant room on the same floor", 25)
    lb = a("steam_branch_length", 8.0, "m", "main to one sterilizer, fittings included", "short branch", 25)
    ins = a("steam_pipe_insulation", 40.0, "mm", "mineral wool on steam pipes", "usual thickness", 25)
    out = 0.0
    n = b["sterilizers_total"]
    for name, q, length, number in (("main", b["steam_peak_minute"], lm, 1), ("branch", b["steam_peak_flow_sterilizer"], lb, n)):
        # branch: main pressure up to the reducing valve at the sterilizer
        dn, di, do = size(q, 1 / s.vg, limit)
        c(f"steam_{name}_nominal_size", dn, "", f"pipe size of the {name}", "smallest pipe below the velocity limit", 25)
        c(f"steam_{name}_inside_diameter", di, "mm", f"inside diameter of the {name}", "pipe table, schedule 10S (recalled)", 25)
        c(f"steam_{name}_flow", q, "kg/h", f"design flow of the {name}",
          "highest minute of the schedule (generators + flash reserve)" if name == "main" else "peak flow of one sterilizer", 25)
        u, re, f, dp = pipe(q, 1 / s.vg, MU_STEAM, di / 1000, length)
        c(f"steam_{name}_velocity", u, "m/s", f"velocity in the {name}", "mass flow x specific volume / area", 25)
        c(f"steam_{name}_pressure_drop", dp, "kPa", f"pressure drop of the {name}",
          "Darcy: f x L/d x density x velocity^2 / 2, density constant", 25)
        w = line_loss(di, do, ins, s.t, b["room_temperature"], b["insulation_conductivity"], b["outside_film_coefficient"])
        c(f"steam_{name}_heat_loss_per_metre", w, "W/m", f"heat loss of the insulated {name}",
          "temperature difference / (insulation + outside film resistance)", 25)
        out += w * length * number * 3.6 / s.hfg
        mass = b["steel_density"] * math.pi / 4 * (do ** 2 - di ** 2) / 1e6 * length
        c(f"steam_{name}_warm_up_condensate", mass * b["steel_heat_capacity"] * (s.t - b["room_temperature"]) / s.hfg, "kg",
          f"steam condensed to warm one cold {name}", "pipe mass x heat capacity x temperature rise / latent heat", 26)
    return c("steam_line_condensate", out, "kg/h", "condensate formed in the main and all branches by heat loss",
             "heat loss / latent heat", 26)


def generation(b, flow, permeate_tds):
    a, c = b.assume, b.compute
    pg = a("generator_pressure", 800.0, "kPa abs", "steam pressure in the generator", "room for pipe loss and reducing valve; small pipes", 23)
    s = steam.saturated(p=pg)
    c("generator_steam_temperature", s.t, "C", "saturation temperature in the generator", "steam tables", 23)
    a("generator_type", "electric", "", "electrically heated stainless steel generators fed with RO permeate",
      "clean, compact, no flue; power does not fall with altitude", 23)
    peak = c("steam_peak_minute", max(flow), "kg/h", "highest minute of the design-day schedule, chambers and jackets",
             "sum of all sterilizers minute by minute", 23)
    q15 = max(sum(flow[i:i + 15]) / 15 for i in range(1440 - 15))
    c("steam_peak_quarter_hour", q15, "kg/h", "highest 15-minute mean", "moving mean of the minute series", 23)
    hourly = [sum(flow[60 * h:60 * h + 60]) / 60 for h in range(24)]
    c("steam_hourly_profile", hourly, "kg/h", "mean steam flow to the sterilizers in each hour", "hour means of the minute series", 23)
    c("steam_sum_of_peaks", b["sterilizers_duty"] * b["steam_peak_flow_sterilizer"], "kg/h",
      "if all duty sterilizers peaked together", "duty number x peak of one", 23)
    margin = a("generator_margin", 1.20, "", "capacity / highest quarter-hour demand", "line losses, wet steam, ageing", 23)
    n = a("generators_duty", 2, "", "generators that together carry the peak", "easy maintenance", 23)
    sb = a("generators_standby", 1, "", "spare generator", "one failure must not stop surgery", 23)
    cap = c("generator_capacity", round_up(q15 * margin / n, 10), "kg/h", "capacity of one generator",
            "quarter-hour peak x margin / duty number, rounded up to 10", 23)
    line = network(b)
    ready_h = 24 - b["sterilizer_day_start"]
    day = sum(flow) / 60 + line * ready_h
    c("steam_design_day", day, "kg/d", "steam produced on the design day", "sum of the minute series + line condensate x hot hours", 23)
    c("steam_mean_hot_hours", day / ready_h, "kg/h", "mean steam flow in the hot hours", "steam of the day / hot hours", 23)
    c("steam_all_running_mean", b["sterilizers_total"] * b["steam_mean_flow_sterilizer"] + line, "kg/h",
      "mean flow if all installed sterilizers run without a break; must stay below the duty capacity",
      "installed number x mean flow + line condensate", 23)
    # blowdown from a balance of dissolved solids: F cf = B cb, F = S + B
    cb = a("generator_water_tds_limit", 500.0, "mg/L", "dissolved solids allowed in the generator water",
           "teaching limit against foaming and carry-over; the maker's limit rules", 23)
    ret = c("condensate_return_fraction", (b["jacket_steam_flow"] * b["sterilizers_duty"] + line) * ready_h / day, "",
            "share of the steam that returns as clean condensate (jackets and lines only)",
            "(jacket + line steam) / steam of the day; chamber condensate goes to the drain", 23)
    makeup_f = lambda x: 1 - ret / (1 + x)                    # share of make-up in the feed
    x = 0.05
    for _ in range(50):
        cf = permeate_tds * makeup_f(x)
        x = max(cf / (cb - cf), 0.02)
    c("blowdown_fraction", x, "", "blowdown / steam", "feed TDS / (limit - feed TDS), never below 0.02", 23)
    c("feed_water_tds", permeate_tds * makeup_f(x), "mg/L", "dissolved solids of the generator feed", "permeate TDS x make-up share", 23)
    feed = c("feed_water_design_day", day * (1 + x), "kg/d", "water into the generators", "steam x (1 + blowdown fraction)", 23)
    make = c("makeup_water_design_day", feed - ret * day, "kg/d", "fresh permeate for steam", "feed water - returned condensate", 23)
    b.compute("blowdown_design_day", x * day, "kg/d", "blowdown water", "blowdown fraction x steam", 23)
    tf = a("feed_tank_temperature", 90.0, "C", "feed tank, open to the air, heated to drive out gas",
           "below boiling at the site", 23)
    c("water_boiling_temperature", steam.t_sat(b["atmospheric_pressure"]), "C", "boiling point of water at the site", "steam tables at atmospheric pressure", 4)
    hf = steam.liquid(101.325, tf).h
    hx = steam.wet(pg, 0.99).h
    c("generator_heat_per_kg", (hx - hf) + x * (s.hf - hf), "kJ/kg", "heat into the generator per kg of steam (dryness 0.99)",
      "steam enthalpy - feed enthalpy + blowdown share x (hot water - feed enthalpy)", 23)
    duty = c("generator_heat_input", cap * b["generator_heat_per_kg"] / 3600, "kW", "heat input of one generator at capacity",
             "capacity x heat per kg / 3600", 23)
    eta = a("generator_electric_efficiency", 0.97, "", "heat to water / electric energy", "only shell losses", 23)
    c("generator_electric_power", duty / eta, "kW", "electric power of one generator", "heat input / efficiency", 23)
    c("generator_total_running_power", n * duty / eta, "kW", "power of the duty generators at full capacity", "duty number x power", 23)
    a("fuel_boiler_efficiency", 0.85, "", "efficiency of the fuel-fired alternative", "small boiler, lower heating value", 23)
    c("fuel_alternative_heat", n * duty / 0.85, "kW", "fuel heat of a fired alternative of the same duty", "heat input / boiler efficiency", 23)
    # makeup from room temperature is heated in the feed tank by electric heat / flash steam
    tank = make * (hf - steam.liquid(101.325, b["room_temperature"]).h)
    c("feed_tank_heat_design_day", tank / 3600, "kWh/d", "heat to warm the make-up to the feed-tank temperature",
      "make-up x (feed enthalpy - enthalpy at room temperature); returned condensate enters at feed temperature", 23)
    e = c("steam_electric_energy_design_day", (day * b["generator_heat_per_kg"] / 3600 + tank / 3600) / eta, "kWh/d",
          "electric energy for steam on the design day", "(generator heat + feed-tank heat) / efficiency", 23)
    c("steam_electric_energy_per_kg", e / day, "kWh/kg", "electric energy for 1 kg of steam", "energy / steam", 23)
    # short peaks: stored heat of the hot water
    mw = a("generator_water_content", 150.0, "kg", "water in one generator", "about one hour of steam", 23)
    p2 = a("generator_pressure_low", 650.0, "kPa abs", "lowest pressure accepted in a short peak", "still 250 kPa above the sterilizer supply", 23)
    s2 = steam.saturated(p=p2)
    c("generator_flash_reserve", n * mw * (s.hf - s2.hf) / ((s.hfg + s2.hfg) / 2), "kg", "steam that the duty generators give when the pressure falls",
      "water content x fall of liquid enthalpy / latent heat", 23)
    level, worst = 0.0, 0.0
    for q in flow:
        level = min(0.0, level + (cap * n - line - q) / 60)
        worst = min(worst, level)
    c("generator_flash_needed", -worst, "kg", "largest shortage above the capacity in the schedule", "running sum of demand - capacity", 23)
    return hourly
