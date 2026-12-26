"""Second route to the Herat numbers: balances at the boundary, not a repeat of the design programs."""
import functools
import math

import ch45_model  # puts companion/ on the path  # noqa: F401
import steam
from bookdata import constant, read, write_output

d = functools.lru_cache(None)(lambda k: read("design", k))
CP = 4.186


# [start: chain]
def raw_water(Y, M, R, D, C, N, wc, U, ww, H, qr, bed, back, loss):
    """The chain of the raw water, m3/d. Volumes m3/d, wc and ww L, H g/m3, qr g/L of resin."""
    permeate = (1 + loss) * (M + R + D + C)
    ro = permeate / Y - C
    process = (N * wc + U * ww) / 1000
    soft = ro + process
    regen = soft * H / qr / 1000 * bed
    return dict(permeate=permeate, ro=ro, process=process, soft=soft, regen=regen, raw=soft + regen + back)
# [end: chain]


def chain(**change):
    v = dict(Y=d("first_pass_recovery"), M=d("makeup_water_design_day") / 1000, R=d("rinse_water_design_day"),
             D=d("dialysis_water_design_day"), C=d("second_pass_concentrate_design_day"), N=d("cycles_design_day"),
             wc=d("soft_water_per_cycle"), U=d("units_design_day"), ww=d("washer_soft_water_per_unit"),
             H=d("raw_hardness"), qr=d("resin_working_capacity"), bed=7.0, back=d("filter_backwash_design_day"),
             loss=d("permeate_loss_fraction"))
    v.update(change)
    return raw_water(**v)


def water_leaves():
    """Every stream that leaves the plant, m3/d. It uses drains and consumers, not the recovery chain."""
    used = d("makeup_water_design_day") / 1000 + d("rinse_water_design_day") + d("dialysis_water_design_day")
    total = used + d("second_pass_concentrate_design_day")
    return {
        "RO concentrate": d("first_pass_permeate_flow") * d("first_pass_run_hours_design_day") * (1 / d("first_pass_recovery") - 1),
        "vacuum pumps and cooling": d("cycles_design_day") * d("soft_water_per_cycle") / 1000,
        "washers": d("units_design_day") * d("washer_soft_water_per_unit") / 1000,
        "dialysis": d("dialysis_water_design_day"),
        "permeate for rinsing": d("rinse_water_design_day"),
        "make-up for steam": d("makeup_water_design_day") / 1000,
        "permeate losses": d("permeate_loss_fraction") * total,
        "softener waste": d("softener_waste_design_day"),
        "filter backwash": d("filter_backwash_design_day")}


def salt():
    """Dissolved solids over the first pass, kg/d: in with the feed, out with permeate and concentrate."""
    q, y = d("first_pass_permeate_flow"), d("first_pass_recovery")
    fresh, back = q / y, d("second_pass_concentrate_design_day") / d("permeate_design_day") * q
    feed = ((fresh - back) * d("softened_tds") + back * d("second_pass_concentrate_tds")) / fresh
    # concentrate salinity belongs to the winter run, where the program gives it
    out = q * d("first_pass_permeate_tds_winter") + d("first_pass_concentrate_flow") * d("first_pass_concentrate_tds")
    return dict(feed_tds=feed, into=fresh * feed / 1000, out=out / 1000)


def cycle_steam(load, doors, start_doors, start_load=None, volume=None):
    """Chamber steam of one cycle (kg), our own code: at each admission the energy balance of the open chamber."""
    v = volume or d("chamber_volume")
    h, t0 = d("supply_enthalpy"), d("room_temperature")
    lo, hi, pe = d("pulse_low_pressure"), d("pulse_high_pressure"), d("exposure_pressure")
    share, keep = d("pulse_approach_fraction"), d("retained_condensate_fraction")
    tl, td, total, heat = (t0 if start_load is None else start_load), start_doors, 0.0, 0.0
    for p2, s in [(hi, share)] * int(d("vacuum_pulses")) + [(pe, 1.0)]:
        a, b = steam.saturated(p=lo), steam.saturated(p=p2)
        q = load * s * (b.t - tl) + doors * s * (b.t - td)
        # m h = [m2 u2 - m1 u1] + mc hf + q  with m = m2 - m1 + mc, in enthalpies: u = h - p v
        m1, m2 = v / a.vg, v / b.vg
        stored = m2 * b.hg - m1 * a.hg - v * (p2 - lo)
        mc = (stored + q - (m2 - m1) * h) / (h - b.hf)
        total, heat = total + m2 - m1 + mc, heat + q
        tl, td = tl + s * (b.t - tl), td + s * (b.t - td)
        drop = keep * mc * b.hfg / (load + doors)
        tl, td = tl - drop, td - drop
    return total, heat


def by_hand():
    """One line for the whole cycle: heat / latent part + steam that fills the space four times."""
    pe, lo, hi, v = d("exposure_pressure"), d("pulse_low_pressure"), d("pulse_high_pressure"), d("chamber_volume")
    rho = lambda p: 1 / steam.saturated(p=p).vg                # noqa: E731
    fill = v * (3 * (rho(hi) - rho(lo)) + rho(pe) - rho(lo))
    cond = d("heat_to_load_and_doors") / (d("supply_enthalpy") - steam.saturated(p=pe).hf)
    return cond, fill


def hand_gap():
    """Why the hand formula gives more steam than the program, kg: two causes, each counted alone, stage by stage."""
    v, h, pe = d("chamber_volume"), d("supply_enthalpy"), d("exposure_pressure")
    lo, hi, share, keep = (d(x) for x in ("pulse_low_pressure", "pulse_high_pressure", "pulse_approach_fraction", "retained_condensate_fraction"))
    load, doors = d("load_heat_capacity"), d("door_heat_capacity")
    tl, td, a, hf = d("room_temperature"), d("door_start_temperature"), steam.saturated(p=lo), steam.saturated(p=pe).hf
    fill_heat = drains = 0.0
    for p2, s in [(hi, share)] * int(d("vacuum_pulses")) + [(pe, 1.0)]:
        b = steam.saturated(p=p2)
        q = load * s * (b.t - tl) + doors * s * (b.t - td)
        fill = v / b.vg - v / a.vg
        stored = v / b.vg * b.hg - v / a.vg * a.hg - v * (p2 - lo)
        surplus = fill * h - stored                              # kJ that the filling steam leaves behind
        fill_heat += surplus / (h - b.hf)
        drains += q / (h - hf) - q / (h - b.hf)                  # condensate leaves at the pressure of its own stage
        drop = keep * (q - surplus) / (h - b.hf) * b.hfg / (load + doors)
        tl, td = tl + s * (b.t - tl) - drop, td + s * (b.t - td) - drop
    return fill_heat, drains


def steam_day():
    """Where the steam of the design day goes, kg/d."""
    hot = 24 - d("sterilizer_day_start")
    return {"chambers": d("cycles_design_day") * d("steam_per_cycle_chamber"),
            "jackets": d("sterilizers_duty") * d("jacket_steam_flow") * hot,
            "pipes": d("steam_line_condensate") * hot}


def energy_day():
    """Electric energy of steam (kWh/d) against the energy that leaves, counted from water at room temperature."""
    h0 = steam.liquid(101.325, d("room_temperature")).h
    pg = steam.saturated(p=d("generator_pressure"))
    s, k = steam_day(), 1 / 3600
    hs, hj = d("supply_enthalpy"), steam.saturated(p=d("exposure_pressure")).hf
    hg = steam.wet(d("generator_pressure"), 0.99).h
    hret = steam.liquid(101.325, d("feed_tank_temperature")).h
    e = d("steam_electric_energy_design_day")
    ret = s["jackets"] + s["pipes"]
    out = {
        "generator shell and heaters": e * (1 - d("generator_electric_efficiency")),
        "chambers": s["chambers"] * (hs - h0) * k,
        "jackets (heat to the room)": s["jackets"] * (hs - hj) * k,
        "pipes (heat to the room)": s["pipes"] * (hg - pg.hf) * k,
        "cooling and flashing of returned condensate": (s["jackets"] * (hj - hret) + s["pipes"] * (pg.hf - hret)) * k,
        "blowdown": d("blowdown_design_day") * (pg.hf - h0) * k}
    out["not explained"] = e - sum(out.values())
    # the design lets the steam arrive drier in the generator (0.99) than at the sterilizer (0.97)
    drop = (s["chambers"] + s["jackets"]) * (hg - hs) * k
    return e, out, drop, ret


def morning():
    """The operating case that the design day leaves out: warming the machines before the first load."""
    c = d("steel_heat_capacity")
    mass = d("chamber_shell_mass") + d("jacket_shell_mass") + 2 * d("door_mass")
    body, doors, td = (d("chamber_shell_mass") + d("jacket_shell_mass")) * c, d("door_heat_capacity"), d("door_start_temperature")
    t0, te = d("room_temperature"), d("exposure_temperature")
    dh = d("supply_enthalpy") - steam.saturated(p=d("exposure_pressure")).hf
    ua = d("sterilizer_heat_loss") / (te - t0) * 1000            # W/K
    tau = mass * c * 1000 / ua / 3600                            # h
    t7 = t0 + (te - t0) * math.exp(-d("sterilizer_day_start") / tau)
    n = d("sterilizers_duty")
    test, _ = cycle_steam(0.0, d("door_heat_capacity"), d("door_start_temperature"))
    free = d("generators_duty") * d("generator_capacity") - d("steam_line_condensate") - n * d("jacket_steam_flow")
    rows = {}
    for name, start in (("ordinary", t7), ("cold", t0)):
        # the test cycle itself warms the doors from 90 C; before it they need to reach only 90 C
        warm = (body * (te - start) + doors * max(td - start, 0.0)) / dh
        need = n * (warm + test)
        rows[name] = dict(start=start, warm=warm, need=need, hours=need / free)
    return dict(mass=mass, body=body, doors=doors, ua=ua, tau=tau, test=test, free=free, dh=dh, rows=rows)


def washers(rise=45.0):
    """Heat of the washer water, kWh/d; outside the boundary of the project's energy number."""
    litres = d("units_design_day") * (d("washer_soft_water_per_unit") + d("final_rinse_per_unit"))
    return litres, litres * CP * rise / 3600


def main():
    out = ["A  raw water: chain", *(f"   {k:10s}{v:9.3f} m3/d" for k, v in chain().items()), "B  water that leaves"]
    w = water_leaves()
    out += [f"   {k:28s}{v:8.3f}" for k, v in w.items()]
    out += [f"   sum {sum(w.values()):.3f}   raw water {d('raw_water_design_day'):.3f}"]
    s = salt()
    out += [f"C  salt kg/h  in {s['into']:.4f}  out {s['out']:.4f}  feed {s['feed_tds']:.1f} mg/L"]
    m, q = cycle_steam(d("load_heat_capacity"), d("door_heat_capacity"), d("door_start_temperature"))
    cond, fill = by_hand()
    out += [f"D  chamber steam {m:.3f} kg, heat {q:.0f} kJ; design {d('steam_per_cycle_chamber')}",
            f"   by hand {cond:.3f} + {fill:.3f} = {cond + fill:.3f} kg",
            "   the hand formula is too high by {:.2f} kg (energy of the filling steam)".format(hand_gap()[0]),
            "   and {:.2f} kg (condensate of the pulses leaves colder)".format(hand_gap()[1])]
    sd = steam_day()
    out += ["E  steam of the day, kg", *(f"   {k:12s}{v:8.1f}" for k, v in sd.items()),
            f"   sum {sum(sd.values()):.1f}; one hot jacket of the standby machine {d('jacket_steam_flow') * 17:.1f}"]
    e, parts, drop, _ = energy_day()
    out += [f"F  energy of steam {e:.1f} kWh/d", *(f"   {k:46s}{v:8.1f}" for k, v in parts.items()),
            f"   fall of dryness 0.99 -> 0.97 explains {drop:.1f}"]
    g = morning()
    out += [f"G  metal {g['mass']:.1f} kg, UA {g['ua']:.2f} W/K, tau {g['tau']:.1f} h, dh {g['dh']:.0f} kJ/kg",
            f"   test cycle {g['test']:.2f} kg, free capacity {g['free']:.1f} kg/h"]
    out += [f"   {k:9s} start {r['start']:.1f} C  warm {r['warm']:.2f} kg  four machines {r['need']:.1f} kg  {r['hours']:.2f} h"
            for k, r in g["rows"].items()]
    out += [f"   body {g['body']:.1f} and doors {g['doors']:.1f} kJ/K",
            f"   water of the four test cycles, at most {4 * d('soft_water_per_cycle') / 1000 * (1 + 7 * d('raw_hardness') / 5e4):.2f} m3/d raw"]
    lit, heat = washers()
    out += [f"H  washers {lit:.0f} L/d, {heat:.0f} kWh/d for 45 K"]
    write_output(__file__, "a_verify", out)


if __name__ == "__main__":

    main()
