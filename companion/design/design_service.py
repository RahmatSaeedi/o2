"""Availability, energy, water and simple cost of a year."""
import math


def k_of_n(k, n, u, beta):
    """Unavailability of 'at least k of n work'; a share beta of the failures hits all together."""
    own, common = u * (1 - beta), u * beta
    if n == k:
        common, own = 0.0, u
    down = sum(math.comb(n, j) * own ** j * (1 - own) ** (n - j) for j in range(n - k + 1, n + 1))
    return 1 - (1 - down) * (1 - common)


def service(b):
    a, c = b.assume, b.compute
    beta = a("common_cause_fraction", 0.05, "", "share of the failures that stop all equal units together", "usual teaching value of the beta-factor model", 33)
    parts = {
        "sterilizer": (1500.0, 24.0, b["sterilizers_duty"], b["sterilizers_total"], "sterilizer"),
        "generator": (4000.0, 24.0, b["generators_duty"], b["generators_duty"] + b["generators_standby"], "steam generator"),
        "first_pass": (2500.0, 24.0, 1, b["first_pass_trains"], "first-pass RO train"),
        "second_pass": (3000.0, 24.0, 1, b["second_pass_units"], "second-pass unit"),
        "pretreatment": (6000.0, 8.0, 1, 1, "filter, softener and carbon (single line)"),
        "power": (500.0, 0.05, 1, 1, "power after generator start (grid + diesel set)"),
    }
    av = {}
    for key, (mtbf, mttr, k, n, words) in parts.items():
        a(f"{key}_mtbf", mtbf, "h", f"mean time between failures: {words}", "teaching value, to be replaced by records", 33)
        a(f"{key}_mttr", mttr, "h", f"mean time to repair: {words}", "spare parts at hand; days if they must be imported", 33)
        u = mttr / (mtbf + mttr)
        av[key] = c(f"{key}_group_availability", 1 - k_of_n(k, n, u, beta), "", f"availability of the group: at least {k} of {n} work",
                    "binomial sum of independent failures and a common-cause share", 33)
    c("sterile_service_availability", av["sterilizer"] * av["generator"] * av["first_pass"] * av["pretreatment"] * av["power"], "",
      "all duty sterilizers with steam, water and power; tank reserve not credited", "product of the groups in series", 33)
    c("dialysis_water_availability", av["first_pass"] * av["second_pass"] * av["pretreatment"] * av["power"], "",
      "dialysis water; tank reserve not credited", "product of the groups in series", 33)
    days = b["working_days_per_year"]
    ratio = b["units_per_day_design_year"] / b["units_design_day"]
    c("mean_to_design_day_ratio", ratio, "", "mean day of the design year / design day", "units per day / units of the design day; used for steam, water and power", 44)
    ep = b["first_pass_pump_power"] * b["first_pass_run_hours_design_day"]
    e2 = b["second_pass_pump_power"] * sum(b["second_pass_run_profile"])
    lp = (b["rinse_loop_pump_power"]) * 24
    vac = b["cycles_design_day"] * b["electric_energy_per_cycle"]
    c("water_plant_energy_design_day", ep + e2 + lp, "kWh/d", "electric energy of both passes and of the rinse loop", "power x running hours, winter", 44)
    tot = c("electric_energy_design_day", b["steam_electric_energy_design_day"] + ep + e2 + lp + vac, "kWh/d", "electric energy of the design day",
            "steam + water plant + vacuum pumps and controls", 44)
    yr = c("electric_energy_per_year", tot * ratio * days, "kWh/a", "electric energy of the design year", "design day x mean ratio x working days", 44)
    wy = c("raw_water_per_year", b["raw_water_design_day"] * ratio * days, "m3/a", "raw water of the design year", "design day x mean ratio x working days", 44)
    sy = c("salt_per_year", b["softener_salt_design_day"] * ratio * days, "kg/a", "softener salt of the design year", "design day x mean ratio x working days", 44)
    pe = a("electricity_price", 0.10, "USD/kWh", "electricity, grid and diesel mixed", "ILLUSTRATIVE; prices change", 44)
    pw = a("water_price", 0.50, "USD/m3", "raw water and drain", "ILLUSTRATIVE", 44)
    ps = a("salt_price", 0.25, "USD/kg", "softener salt", "ILLUSTRATIVE", 44)
    inv = a("investment_cost", 900000.0, "USD", "sterilizers, steam and water plant installed", "ILLUSTRATIVE round value, no quotation", 44)
    mf = a("maintenance_cost_fraction", 0.05, "1/a", "yearly maintenance / investment", "ILLUSTRATIVE", 44)
    i = a("discount_rate", 0.08, "1/a", "real discount rate", "ILLUSTRATIVE", 44)
    n = b["sterilizer_design_life"]
    run = c("running_cost_per_year", yr * pe + wy * pw + sy * ps + mf * inv, "USD/a", "energy, water, salt, maintenance; no wages",
            "sum of quantity x price + maintenance share x investment", 44)
    f = c("present_worth_factor", (1 - (1 + i) ** -n) / i, "a", "present worth of 1 USD a year over the design life", "(1 - (1 + i)^-n) / i", 44)
    c("life_cycle_cost", inv + f * run, "USD", "investment + present worth of the running cost", "investment + factor x yearly cost", 44)
    c("steam_cost_per_unit", b["steam_electric_energy_design_day"] / b["units_design_day"] * pe, "USD/unit", "electricity for steam of one unit",
      "steam energy / units x price", 44)
