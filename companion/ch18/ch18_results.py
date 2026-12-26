"""Print every number of chapter 18 and write the data of its figures."""
from __future__ import annotations

import math
import os

from ch18_architecture import *  # noqa: F401,F403
from ch18_architecture import HERE, YEAR, d
import ch18_studio as st
from bookdata import publish
import bookdata
import textwrap

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


def write_output(program, name, lines):
    """Fold long lines so that they fit the printed page."""
    bookdata.write_output(program, name, [p for s in lines for p in
                                          (textwrap.wrap(s, 78, subsequent_indent="      ", drop_whitespace=False) or [""])])


def table(name, head, rows):
    with open(os.path.join(DATA, f"ch18-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "\n" + "\n".join(",".join(f"{v:.5g}" if isinstance(v, float) else str(v) for v in r) for r in rows) + "\n")


def main():
    out = ["WATER BALANCE OF THE DESIGN DAY, m3/d"]
    loss = d("permeate_design_day") * d("permeate_loss_fraction") / (1 + d("permeate_loss_fraction"))
    uses = {"process (vacuum pumps, cooling, washers)": d("softened_water_process_design_day"),
            "dialysis": d("dialysis_water_design_day"), "RO concentrate": d("first_pass_concentrate_design_day"),
            "rinse": d("rinse_water_design_day"), "backwash": d("filter_backwash_design_day"),
            "softener waste": d("softener_waste_design_day"), "make-up for steam": d("makeup_water_design_day") / 1000,
            "permeate losses": loss}
    out += [f"  {k:42s}{v:8.3f}" for k, v in uses.items()]
    out += [f"  {'sum':42s}{sum(uses.values()):8.3f}   raw water {d('raw_water_design_day'):.3f}"]
    write_output(__file__, "a_balance", out)

    q = d("steam_main_heat_loss_per_metre")
    out = ["STEAM SOURCE",
           f"  heat of the steam of the day      {steam_heat_day():8.1f} kWh, {steam_heat_day() / d('steam_design_day'):.4f} kWh/kg",
           f"  line loss {q:.2f} W/m, {CENTRAL_LINE:.0f} m: {q * CENTRAL_LINE / 1000:.3f} kW, {q * CENTRAL_LINE * 24 / 1000:.1f} kWh/d",
           f"  loss / steam heat at {CENTRAL_LINE:.0f} m          {line_loss_ratio(CENTRAL_LINE):8.4f}",
           f"  electric beside users             {steam_cost():8.4f} USD/kg",
           f"  fired, 0 m / {CENTRAL_LINE:.0f} m                 {steam_cost(0):8.4f} {steam_cost(CENTRAL_LINE):8.4f} USD/kg",
           f"  break-even length                 {break_even_length():8.1f} m",
           f"  ratio 1+l at break-even           {1 + line_loss_ratio(break_even_length()):8.4f}",
           f"  air density Herat, Kabul / sea level, same T: {d('atmospheric_pressure') / 101.325:.3f} {read('design', 'atmospheric_pressure_kabul') / 101.325:.3f}",
           f"  power of duty generators          {d('generator_total_running_power'):8.2f} kW"]
    e = heat_per_kg()
    out += [f"  e_s = {e['generator']:.4f} (generator, blowdown share {e['blowdown']:.4f}) + {e['feed_tank']:.4f} (feed tank) = {e['generator'] + e['feed_tank']:.4f} kWh/kg",
            f"  heat loss from the formula, outside 26.7 / 33.4 / 42.2 mm: {pipe_loss(26.7):.2f} {pipe_loss(33.4):.2f} {pipe_loss(42.2):.2f} W/m",
            f"  this DN20 main loses all pressure at 148 kg/h after {40 * 800 / 2 / d('steam_main_pressure_drop'):.0f} m"]
    ratio = pipe_loss(42.2) / q
    out += [f"  pipe of 42.2 mm: loss ratio at 300 m {line_loss_ratio(300) * ratio:.3f}, cost {steam_cost(0) * (1 + line_loss_ratio(300) * ratio):.4f} USD/kg, break-even {break_even_length() / ratio:.0f} m"]
    write_output(__file__, "b_steam", out)
    table("steamcost", "length,electric,fired", [(float(x), steam_cost(), steam_cost(x)) for x in range(0, 401, 20)])

    out = ["HOURS A YEAR WITHOUT SERVICE, one unit and group, no tank"]
    for name, need, n in (("sterilizer", 4, 5), ("generator", 2, 3), ("first_pass", 1, 2), ("second_pass", 1, 2),
                          ("pretreatment", 1, 1), ("power", 1, 1)):
        u = off(d(name + "_mtbf"), d(name + "_mttr"))
        g = group_off(need, n, u, d("common_cause_fraction"), d(name + "_mttr"))
        out.append(f"  {name:13s}{need} of {n}  one {u:.6f} {u * YEAR:8.2f} h   group {g:.3e} {g * YEAR:7.2f} h"
                   f"  design {1 - d(name + '_group_availability'):.3e}")
    base = dialysis_hours()
    out += ["  dialysis: " + "  ".join(f"{k} {v:.2f}" for k, v in base.items())]
    write_output(__file__, "c_hours", out)

    u, rep = off(d("first_pass_mtbf"), d("first_pass_mttr")), d("first_pass_mttr")
    out = [f"NUMBER OF UNITS, u = {u:.6f}, common share {d('common_cause_fraction')}",
           "  need/n   independent only   with common share   h/a without, with"]
    rows = []
    for need, n in ((1, 1), (1, 2), (1, 3), (2, 2), (2, 3)):
        a, b = group_off(need, n, u, 0.0, rep), group_off(need, n, u, d("common_cause_fraction"), rep)
        out.append(f"  {need} of {n}   {a:.4e}         {b:.4e}          {a * YEAR:8.2f} {b * YEAR:8.2f}")
        rows.append((f"{need}of{n}", a * YEAR, b * YEAR))
    out += [f"  common part alone {u * .05:.4e}, {u * .05 * YEAR:.2f} h",
            f"  share of events 0.047 that hit both of a pair -> share of the failures of one unit {2 * .047 / 1.047:.3f};"
            f" halved 0.0235 -> {2 * .0235 / 1.0235:.3f}"]
    com = .05 * u * YEAR
    table("common", "n,common,own", [(n, com, group_off(1, n, u, .05, rep) * YEAR - com) for n in (1, 2, 3)])
    write_output(__file__, "d_units", out)

    out = ["TANK"]
    for rep in (8.0, 12.0, 24.0):
        out.append(f"  repair {rep:4.0f} h: beyond 4 h {math.exp(-4 / rep):.4f}  beyond 8 h {math.exp(-8 / rep):.4f}")
    for r in (0.0, 4.0, 8.0):
        x = dialysis_hours(reserve=r)
        out.append(f"  reserve {r:.0f} h: " + "  ".join(f"{k} {v:.3f}" for k, v in x.items()))
    for r in (4, 8):
        v, res = tank_volume(r)
        out.append(f"  reserve {r} h: water {res:.3f} m3, nominal {v} m3, mean residence {water_age(v):.2f} h")
    fr = d("generator_flash_reserve")
    mean = d("steam_mean_hot_hours")
    per = fr / (d("generators_duty") * d("generator_water_content"))
    out += [f"  steam reserve {fr:.3f} kg, mean flow {mean:.2f} kg/h: {fr / mean * 60:.2f} min",
            f"  steam per kg of hot water {per:.5f}; 4 h of steam {4 * mean:.1f} kg need {4 * mean / per:.0f} kg water"]
    write_output(__file__, "f_tank", out)
    table("tail", "t,r8,r24", [(t / 2, math.exp(-t / 16), math.exp(-t / 48)) for t in range(0, 49)])

    m, b = d("steam_main_flow"), d("steam_branch_flow")
    p0, lim, atm = d("generator_pressure"), guide_limit(), d("atmospheric_pressure")
    low = {k: lowest_generator_pressure(k) for k in (2, 3)}
    out = ["PRESSURE BEFORE THE REDUCING VALVE, kPa absolute (steam density follows the pressure)",
           f"  guide limit: 10 % of the gauge pressure {p0 - atm:.2f}: {lim:.2f} kPa"]
    rows = [("no flow", 0.0, p0), ("design minute, generator at 800", m, p0), ("design minute, two generators", m, low[2]),
            ("design minute, three generators", m, low[3]), ("design minute, working limit", m, 650.0),
            ("two admissions, generator at 800", 2 * b, p0), ("two admissions, working limit", 2 * b, 650.0)]
    for name, f, pg in rows:
        p = steam_pressure(f, b if f else 0.0, pg)
        out.append(f"  {name:33s}{f:7.2f} kg/h  gen {pg:5.1f}  P5 {p:6.1f}  fall {(p0 - p):5.1f} = {(p0 - p) / (p0 - atm) * 100:4.1f} % of gauge")
    dm, db = d("steam_main_pressure_drop"), d("steam_branch_pressure_drop")
    room = (p0 ** 2 - lim ** 2) / (2 * p0)
    flow = m * math.sqrt((room - db) / dm)
    big = 27.9 / 22.5
    dm25 = dm * big ** -5
    p25 = math.sqrt(low[3] ** 2 - 2 * p0 * (dm25 + db))
    out += [f"  (P0^2 - Plim^2)/(2 P0) = {room:.2f} kPa; main flow at the limit, generator at 800: {flow:.1f} kg/h",
            f"  with density held constant: {p0 - dm - db:.1f} and {p0 - dm * (2 * b / m) ** 2 - db:.1f}",
            f"  end of the main, two admissions, generator at 800: {math.sqrt(p0 ** 2 - 2 * p0 * dm * (2 * b / m) ** 2):.1f}; design minute {math.sqrt(p0 ** 2 - 2 * p0 * dm):.1f}",
            f"  end of the main, design minute, two generators: {math.sqrt(low[2] ** 2 - 2 * p0 * dm):.1f}",
            f"  main 27.9 instead of 22.5 mm: friction term {dm25:.1f}; design minute with three generators {p25:.0f} kPa",
            f"  velocity at the start of the main {d('steam_main_velocity'):.1f} and {d('steam_main_velocity') * 2 * b / m:.1f} m/s",
            f"  supply 400 abs = {400 - atm:.2f} gauge; 400 gauge = {400 + atm:.2f} abs; 800 abs = {800 - atm:.2f} gauge",
            f"  example 3: friction allowed in the main {room - db:.1f} of {dm * (2 * b / m) ** 2:.1f}: diameter x {(dm * (2 * b / m) ** 2 / (room - db)) ** .2:.3f};"
            f" speed 25 m/s needs x {math.sqrt(d('steam_main_velocity') * 2 * b / m / 25):.3f}"]
    write_output(__file__, "h_pressure", out)
    table("pressure", "x,hold,two,both", [(0.5, p0, low[2], p0), (1.5, math.sqrt(p0 ** 2 - 2 * p0 * dm), math.sqrt(low[2] ** 2 - 2 * p0 * dm),
          math.sqrt(p0 ** 2 - 2 * p0 * dm * (2 * b / m) ** 2)), (2.5, steam_pressure(m, b), steam_pressure(m, b, low[2]), steam_pressure(2 * b, b))])

    out = ["SPREADING OF A FAULT"]
    for v in (10.0, 16.0):
        tau = water_age(v)
        t = time_to_limit(d("first_pass_permeate_tds"), BAD_PERMEATE, TANK_LIMIT, tau)
        back = -tau * math.log((TANK_LIMIT - 28.014) / (BAD_PERMEATE - 28.014))
        out.append(f"  tank {v:.0f} m3: tau {tau:.2f} h, limit reached after {t:.3f} h; washing out from 200 to 50: {back:.1f} h")
        busy = v * d("tank_usable_fraction") / d("first_pass_permeate_flow")
        out.append(f"    while a train runs: tau {busy:.2f} h, limit after {time_to_limit(28.014, BAD_PERMEATE, TANK_LIMIT, busy):.2f} h")
    pre = off(d("pretreatment_mtbf"), d("pretreatment_mttr"))
    pair = group_off(1, 2, pre, .05, 8.0)
    out += [f"  process water without buffer: one line {pre * YEAR:.2f} h/a, two lines {pair * YEAR:.2f} h/a, saved {(pre - pair) * YEAR:.2f}"]
    write_output(__file__, "i_spread", out)
    table("spread", "t,small,big", [(t / 2, *(BAD_PERMEATE + (28.014 - BAD_PERMEATE) * math.exp(-t / 2 / water_age(v)) for v in (10., 16.))) for t in range(0, 49)])

    o = options()
    out = ["OPTIONS (prices invented)", f"  present-worth factor {present_factor():.4f}, life factor {life_cost(1.0):.4f}"]
    for k, r in o.items():
        out.append(f"  {k:6s} price {r['price']:7.0f} life {r['cost']:7.0f} off {r['off']:6.2f} saved {r['saved']:5.2f} age {r['age']:5.2f}"
                   f" process off {r['process']:5.2f}")
    val, sc = scores(WEIGHTS)
    out += [f"  value {c:8s}" + "  ".join(f"{k} {v:.3f}" for k, v in x.items()) for c, x in val.items()]
    out += ["  score " + "  ".join(f"{k} {v:.3f}" for k, v in sc.items()),
            f"  value of an hour: tank {hour_price('tank'):.0f}, line {hour_price('line'):.0f}, line instead of tank {hour_price('line', 'tank'):.0f} USD",
            "  with soft water at half value: " + ", ".join(f"{n} {hour_price(*k, soft=SOFT_VALUE):.0f}" for n, k in
                                                          (("tank", ("tank",)), ("line", ("line",)), ("line instead of tank", ("line", "tank"))))]
    with_train = scores(WEIGHTS, leave_out=())[1]
    out += ["  score if the dominated option had stayed " + "  ".join(f"{k} {v:.3f}" for k, v in with_train.items())]
    h = options(hourly=True)
    c10, c16 = cover_by_hour(10.0), cover_by_hour(16.0)
    out += [f"COVER HOUR BY HOUR: 10 m3 least {min(c10):.1f} mean {sum(c10) / 24:.1f} h; 16 m3 least {min(c16):.1f} mean {sum(c16) / 24:.1f} h",
            "  off " + "  ".join(f"{k} {v['off']:.2f}" for k, v in h.items()) + "   saved " + "  ".join(f"{k} {v['saved']:.2f}" for k, v in h.items()),
            "  value of an hour, dialysis only: " + ", ".join(f"{n} {hour_price(*k, hourly=True):.0f}" for n, k in
                                                              (("tank", ("tank",)), ("line", ("line",)), ("line instead of tank", ("line", "tank")))),
            "  with soft water at half value: " + ", ".join(f"{n} {hour_price(*k, soft=SOFT_VALUE, hourly=True):.0f}" for n, k in
                                                            (("tank", ("tank",)), ("line", ("line",)), ("line instead of tank", ("line", "tank"))))]
    sv, sp, ss = soft_tank()
    out += [f"SOFT-WATER TANK {SOFT_TANK_HOURS:.0f} h: {sv} m3 nominal, {sp:.0f} USD, saves {ss:.2f} h/a of soft water;"
            f" life cost {life_cost(sp):.0f}, value of an equal hour {life_cost(sp) / (present_factor() * ss * SOFT_VALUE):.0f} USD/h",
            f"  fewer than 4 of 5 sterilizers: {YEAR * group_off(4, 5, off(d('sterilizer_mtbf'), d('sterilizer_mttr')), .05, d('sterilizer_mttr')):.1f} h/a"
            f" and generators {YEAR * group_off(2, 3, off(d('generator_mtbf'), d('generator_mttr')), .05, d('generator_mttr')):.1f}"]
    s0, s1 = (scores(with_cost_weight(w))[1] for w in (0.0, 1.0))
    a = s0["line"] - s0["none"]
    b = s1["line"] - s1["none"]
    out += [f"  cost weight at which 'none' equals 'line': {a / (a - b):.3f}",
            "  scores at that weight " + "  ".join(f"{k} {v:.3f}" for k, v in scores(with_cost_weight(a / (a - b)))[1].items())]
    out += ["SENSITIVITY: saved hours train / line / tank"]
    def saved(**kw):
        b0 = dialysis_hours(reserve=4, **kw)["sum"]
        return [b0 - dialysis_hours(train=1, reserve=4, **kw)["sum"], b0 - dialysis_hours(line=1, reserve=4, **kw)["sum"],
                b0 - dialysis_hours(reserve=8, **kw)["sum"]]
    for sh in (0.0, 0.02, 0.05, 0.10, 0.20):
        out.append(f"  common share {sh:4.2f}: " + "  ".join(f"{v:6.2f}" for v in saved(share=sh)))
    for up in (3000., 6000., 12000., 24000., 48000., 96000.):
        out.append(f"  pretreatment up {up:6.0f} h: " + "  ".join(f"{v:6.2f}" for v in saved(pre_up=up)))
    for up in (12000., 24000.):
        t, ln, tk = saved(pre_up=up)
        u1 = off(up, 8.0)
        soft = SOFT_VALUE * YEAR * (u1 - group_off(1, 2, u1, .05, 8.0))
        c = {k: v["cost"] for k, v in o.items()}
        out.append(f"  pretreatment up {up:.0f} h, soft water at half value: line instead of tank "
                   f"{(c['line'] - c['tank']) / (present_factor() * (ln + soft - tk)):.0f}, line {c['line'] / (present_factor() * (ln + soft)):.0f},"
                   f" tank {c['tank'] / (present_factor() * tk):.0f} USD/h")

    def cross(i):
        lo, hi = 3000., 1e6
        for _ in range(60):
            mid = math.sqrt(lo * hi)
            s = saved(pre_up=mid)
            lo, hi = (mid, hi) if s[1] > s[i] else (lo, mid)
        return lo
    out += [f"  line = tank at {cross(2):.0f} h, line = train at {cross(0):.0f} h"]
    write_output(__file__, "j_options", out)
    names = ("none", "train", "tank", "line")
    parts = [dialysis_hours(reserve=4), dialysis_hours(train=1, reserve=4), dialysis_hours(reserve=8), dialysis_hours(line=1, reserve=4)]
    table("options", "n,pre,first,second,power", [(i, p["pre"], p["first"], p["second"], p["power"]) for i, p in enumerate(parts)])

    e, f, l = st.steam_costs()
    out = ["DESIGN STUDIO", f"  electric {e:.4f}  fired {f:.4f} USD/kg  loss ratio {l:.4f}  break-even {st.break_even():.1f} m",
           f"  tank reserve {st.reserve():.2f} h"]
    for t, li in ((1, 1), (2, 1), (1, 2), (2, 2)):
        r, p, s = st.hours(t, li)
        out.append(f"  RO {t}, pretreatment {li}: RO {r:7.2f}  pretreatment {p:6.2f}  sum {s:7.2f} h/a")
    write_output(__file__, "s_studio", out)

    # worked examples and exercises
    ext = []
    ext.append(f"ex1 laundry: steam 5x: ratio at 300 m {line_loss_ratio(300) / 5:.4f}, cost {steam_cost(0) * (1 + line_loss_ratio(300) / 5):.4f}, break-even {5 * break_even_length():.0f} m")
    u24, u8 = off(2500, 24), off(2500, 8)
    for r, uu in ((24., u24), (8., u8)):
        g = group_off(1, 2, uu, .05, r, 4.0)
        ext.append(f"ex2 repair {r:.0f} h: u {uu:.6f} group beyond 4 h {g:.4e} {g * YEAR:.3f} h/a; common {uu * .05 * YEAR * math.exp(-4 / r):.3f}")
    ext.append(f"exercise 3 of 4 units, u=.01: {group_off(3, 4, .01, 0, 24):.4e}; with .05 {group_off(3, 4, .01, .05, 24):.4e} -> {group_off(3, 4, .01, .05, 24) * YEAR:.2f} h/a")
    ext.append(f"exercise unit up 4000 rep 40: u {off(4000, 40):.5f} {off(4000, 40) * YEAR:.1f} h")
    ext.append(f"exercise tank needed to halve, rep 24: {24 * math.log(2):.2f} h; rep 8: {8 * math.log(2):.2f} h")
    ext.append(f"exercise three second-pass: {(group_off(1, 2, off(3000, 24), .05, 24) - group_off(1, 3, off(3000, 24), .05, 24)) * YEAR:.3f} h/a")
    ext.append(f"exercise electricity 0.06: break-even ratio {0.06 * .85 / (.08 * .97) - 1:.4f}; electric {steam_cost() * .6:.4f}")
    ext.append(f"exercise fired fuel 0.04: length {(0.1 * .85 / (.04 * .97) - 1) * steam_heat_day() / (24 * d('steam_main_heat_loss_per_metre') / 1000):.0f} m")
    k = "_kabul"
    ext.append(f"Kabul: raw {read('design', 'raw_water_design_day' + k):.2f} m3/d; 400 abs gauge {400 - read('design', 'atmospheric_pressure' + k):.2f}")
    write_output(__file__, "m_examples", ext)

    src, day = "companion/ch18/ch18_results.py", "2026-12-25"
    rec = lambda v, un, note: dict(value=float(f"{v:.5g}"), unit=un, note=note, tag="computed", source=src, retrieved=day)  # noqa: E731
    publish("ch18", {
        "dialysis_off_hours_with_tank": rec(o["none"]["off"], "h/a", "hours a year without dialysis water, base design, 4 h tank reserve credited"),
        "dialysis_off_hours_saved_by_second_pretreatment_line": rec(o["line"]["saved"], "h/a", "hours a year saved by a second pretreatment line"),
        "dialysis_off_hours_saved_by_third_first_pass_train": rec(o["train"]["saved"], "h/a", "hours a year saved by a third first-pass train"),
        "dialysis_off_hours_saved_by_larger_tank": rec(o["tank"]["saved"], "h/a", "hours a year saved by a tank with 8 h reserve (16 m3)"),
        "process_water_off_hours_saved_by_second_pretreatment_line": rec(o["none"]["process"] - o["line"]["process"], "h/a", "hours a year of softened process water saved by a second pretreatment line"),
    })


if __name__ == "__main__":
    main()
