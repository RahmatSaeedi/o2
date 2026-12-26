"""Workload of the sterile service, and the water need of the dialysis unit."""

ARRIVAL = [0, 0, 0, 0, 0, 0, 0, .02, .03, .05, .07, .08, .09, .10, .10, .10,
           .09, .08, .07, .05, .03, .02, .02, 0]        # share of a day's units, by hour
LEH = "low / expected / high band for sensitivity"


def workload(b):
    a = b.assume
    beds = a("hospital_beds", 800, "beds", "size of the fictional hospital", "the author's case", 15)
    occ = a("bed_occupancy", 0.85, "", "share of beds in use", "busy public hospital", 15)
    er = a("elective_rooms", 14, "rooms", "operating rooms with a daytime list", "about one room for 57 beds", 15)
    a("emergency_rooms", 2, "rooms", "operating rooms kept for emergencies", "open day and night", 15)
    cpr = a("elective_cases_per_room", dict(low=3.0, expected=4.0, high=5.0), "cases/(room d)",
            "operations in one elective room in a working day", LEH, 15)
    em = a("emergency_cases_per_day", dict(low=8.0, expected=10.0, high=14.0), "cases/d", "emergency operations", LEH, 15)
    upc = a("units_per_case", dict(low=2.0, expected=2.5, high=3.0), "units/case",
            "steam-sterilized units per operation (one unit = 30 x 30 x 60 cm, 54 L)", LEH, 15)
    wards = a("ward_units_per_occupied_bed", 0.05, "units/(bed d)", "dressing sets of the wards",
              "one unit a day for 20 patients", 15)
    other = a("other_units_per_day", 20.0, "units/d", "delivery rooms, clinics, dental, dialysis unit", "round value", 15)
    a("sterilization_unit_volume", 54.0, "L", "volume of one sterilization unit", "0.3 x 0.3 x 0.6 m, by definition", 15)
    growth = a("workload_growth_rate", dict(low=0.01, expected=0.02, high=0.03), "1/a", "yearly growth of the units", LEH, 15)
    years = a("workload_growth_years", 10, "a", "years of growth that the design carries", "half of the design life", 15)
    peak = a("peak_day_factor", dict(low=1.15, expected=1.25, high=1.35), "", "busiest usual day / mean day", LEH, 15)
    res = a("emergency_reserve_fraction", 0.10, "", "extra units for a mass-casualty day", "disaster plan, round value", 15)
    c = b.compute
    cases = c("cases_per_day", er * cpr + em, "cases/d", "all operations of a working day",
              "elective rooms x cases per room + emergency cases", 15)
    c("units_surgery_per_day", cases * upc, "units/d", "units from operations", "cases x units per case", 15)
    c("units_wards_per_day", beds * occ * wards, "units/d", "units from the wards",
      "beds x occupancy x units per occupied bed", 15)
    day = c("units_per_day", cases * upc + beds * occ * wards + other, "units/d", "units of a mean working day, today",
            "surgery + wards + other", 15)
    g = c("workload_growth_factor", (1 + growth) ** years, "", "growth until the design year",
          "(1 + growth rate) ^ years", 15)
    c("units_per_day_design_year", day * g, "units/d", "units of a mean day in the design year",
      "units today x growth factor", 15)
    pk = c("units_peak_day", day * g * peak, "units/d", "units of the peak day in the design year",
           "units today x growth x peak-day factor", 15)
    c("units_design_day", pk * (1 + res), "units/d", "DESIGN DAY: peak day with emergency reserve",
      "peak day x (1 + reserve)", 15)
    a("arrival_profile", ARRIVAL, "", "share of the day's units ready for sterilization in each hour 0..23",
      "late-morning to afternoon hump after the operating lists", 15)
    a("working_days_per_year", 350, "d/a", "days of sterilizer operation in a year", "reduced work on holidays", 15)


def dialysis(b):
    a, c = b.assume, b.compute
    n = a("dialysis_stations", dict(low=18, expected=24, high=30), "stations", "dialysis places", LEH, 16)
    s = a("dialysis_shifts_design", dict(low=2, expected=3, high=3), "shifts/d", "shifts of the design day",
          "two shifts today, three in the design year", 16)
    a("dialysis_shifts_today", 2, "shifts/d", "shifts at opening", "usual start", 16)
    h = a("dialysis_treatment_time", 4.0, "h", "time of one treatment used for the water balance (not a prescription)",
          "commonly quoted session", 16)
    q = a("dialysate_flow", 500.0, "mL/min", "dialysate flow of one machine; taken as all water",
          "standard flow; the few percent of concentrate are ignored, safe side", 16)
    r = a("dialysis_rinse_per_treatment", 20.0, "L", "water to rinse and disinfect one machine between treatments",
          "round value", 16)
    d = c("dialysate_per_treatment", q * 60 * h / 1000, "L", "dialysate of one treatment",
          "flow x 60 min/h x treatment time", 16)
    t = c("dialysis_water_per_treatment", d + r, "L", "water of one treatment with rinse", "dialysate + rinse", 16)
    c("dialysis_treatments_design_day", n * s, "1/d", "treatments of the design day", "stations x shifts", 16)
    c("dialysis_water_design_day", n * s * t / 1000, "m3/d", "water used by dialysis on the design day",
      "treatments x water per treatment", 16)
    c("dialysis_water_today", n * b["dialysis_shifts_today"] * t / 1000, "m3/d", "water used by dialysis at opening",
      "stations x shifts today x water per treatment", 16)
    c("dialysis_station_flow_total", n * q * 60 / 1e6, "m3/h", "all stations running together",
      "stations x dialysate flow", 16)
    starts = [6, 11, 16][:s]
    hourly = [0.0] * 24
    for st in starts:
        for k in range(int(h)):
            hourly[st + k] += n * q * 60 / 1e6
        hourly[st + int(h)] += n * r / 1000
    a("dialysis_shift_starts", starts, "h", "hour of the day at which each shift starts",
      "four hours of treatment and one hour to change over", 16)
    c("dialysis_hourly_profile", hourly, "m3/h", "water drawn by the stations in each hour 0..23",
      "stations x flow in treatment hours, rinse in the change-over hour", 16)
