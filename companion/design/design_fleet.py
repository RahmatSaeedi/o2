"""How many sterilizers, and what happens hour by hour on the design day."""
import math

from design_cycle import cycle_minutes


def simulate(units, arrival, n, occupied, per_cycle, stagger, first, ready_at):
    """First come, first served, on a 1-minute clock. Returns start minutes and waiting units."""
    waiting, free, starts, queue = 0.0, [ready_at] * n, [], []
    next_start, left = 0, units
    for minute in range(first * 60, 30 * 60):
        hour = minute // 60
        new = units * arrival[hour] / 60 if hour < 24 else 0.0
        waiting += new
        left -= new
        ready = [i for i in range(n) if free[i] <= minute]
        flush = left < 1e-6 and waiting > 1e-6
        if ready and minute >= next_start and (waiting >= per_cycle - 1e-9 or flush):
            starts.append(minute)
            waiting -= min(waiting, per_cycle)
            free[ready[0]] = minute + occupied
            next_start = minute + stagger
        queue.append(waiting)
        if left < 1e-6 and waiting < 1e-6:
            break
    return starts, max(queue)


def fleet(b):
    a, c = b.assume, b.compute
    fill = a("load_fill_fraction", 0.85, "", "mean filling of a load", "sets do not pack perfectly", 20)
    h0 = a("sterilizer_day_start", 7, "h", "hour of the first load", "two shifts", 20)
    h1 = a("sterilizer_day_end", 23, "h", "hour at which the second shift ends", "two shifts", 20)
    test = a("daily_test_time", 1.0, "h", "warm-up, air-removal test and leak test of each sterilizer before the first load",
             "done before the loads of the day", 20)
    use = a("sterilizer_time_efficiency", 0.85, "", "share of the working time that can really be used",
            "waiting for loads and people", 20)
    st = a("start_interval", 10, "min", "shortest time between two starts", "one loading crew; also smooths the steam", 20)
    per = c("units_per_cycle", b["chamber_units"] * fill, "units", "units in a mean load", "chamber units x filling", 20)
    occ = b["sterilizer_occupied_time"]
    need = c("cycles_design_day", int(math.ceil(b["units_design_day"] / per)), "1/d", "loads of the design day",
             "units of the design day / units per load, rounded up", 20)
    c("cycles_today", b["units_per_day"] / per, "1/d", "mean loads of a day at opening", "units per day / units per load", 20)
    c("cycles_design_year_mean", b["units_per_day_design_year"] / per, "1/d", "mean loads of a day in the design year",
      "units per day in the design year / units per load", 20)
    cap = c("cycles_per_sterilizer_day", (h1 - h0 - test) * 60 * use / occ, "1/d", "loads one sterilizer can do in a day",
            "(working time - tests) x efficiency / occupied time", 20)
    n = c("sterilizers_duty", int(math.ceil(need / cap)), "", "sterilizers needed on the design day",
          "loads / loads per sterilizer, rounded up", 20)
    sb = a("sterilizers_standby", 1, "", "extra sterilizer for failure and maintenance", "one failure must not stop surgery", 20)
    c("sterilizers_total", n + sb, "", "sterilizers installed", "duty + standby", 20)
    c("sterilizer_utilisation_design_day", need / (n * (h1 - h0 - test) * 60 / occ), "", "busy time / working time of the duty machines",
      "loads x occupied time / (duty machines x working time after tests)", 20)
    c("sterilizer_utilisation_today", b["cycles_today"] / ((n + sb) * (h1 - h0 - test) * 60 / occ), "",
      "the same for all machines at opening", "loads today x occupied time / (all machines x working time)", 20)
    starts, queue = simulate(b["units_design_day"], b["arrival_profile"], n, int(occ), per, st, h0, int((h0 + test) * 60))
    c("schedule_start_minutes", starts, "min", "start (loading) of every load of the design day, minutes after midnight",
      "minute-by-minute schedule: start when a full load waits and a machine is free", 20)
    c("schedule_starts_per_hour", [sum(1 for s in starts if s // 60 == h) for h in range(24)], "1/h",
      "loads started in each hour 0..23", "count of the schedule", 20)
    c("schedule_largest_queue", queue, "units", "largest number of units waiting", "maximum of the schedule", 20)
    c("schedule_last_load_end", (starts[-1] + occ) / 60, "h", "hour at which the last load is out", "last start + occupied time", 20)
    one = cycle_minutes(b)
    flow = [0.0] * 1920
    for s in starts:
        for i, x in enumerate(one):
            flow[s + i] += x
    base = b["jacket_steam_flow"] * n
    flow = [x + (base if h0 * 60 <= i < 24 * 60 else 0) for i, x in enumerate(flow)]
    # what runs past midnight is wrapped to the start of the day, so that the day balance closes
    flow = [flow[i] + (flow[i + 1440] if i < 480 else 0) for i in range(1440)]
    c("schedule_most_running", max(sum(1 for s in starts if s <= m < s + occ) for m in range(1920)), "",
      "most sterilizers occupied together", "maximum of the schedule", 20)
    return flow
