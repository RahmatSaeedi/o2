"""Chapter 5, lesson h and examples: warm-up energy, time, loss and condensate of a sample chamber.

    python companion/ch05/ch05_warmup.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import publish  # noqa: E402
from ch05_steady import CSV, constant, outside, wool, write_output  # noqa: E402
from steam import liquid, saturated  # noqa: E402

CS, RHO = constant("stainless_304_heat_capacity"), constant("stainless_304_density")
RI, LEN, WALL, EXTRA = 0.25, 1.0, 0.006, 24.0        # m, m, m, kg (door ring, rails)
H, TA, TS, SUPPLY = 8.0, 20.0, 134.0, 30.0           # W/m2K, C, C, kg/h
KW = wool(85)


def shell_mass():
    ro = RI + WALL
    return RHO * (math.pi * (ro**2 - RI**2) * LEN + 2 * math.pi * ro**2 * WALL)


def loss_coefficient(t):
    """UA (W/K) of the chamber under insulation of thickness t (m)."""
    r1 = RI + WALL
    r2 = r1 + t
    side = 2 * math.pi * LEN / (math.log(r2 / r1) / KW + 1 / (H * r2))
    ends = 2 * math.pi * r1**2 / (t / KW + 1 / H)
    return side + ends


# [start: warm]
def warm_up(capacity, ua, steam, hfg, start, end, ambient):
    """Time (s) and steam (kg) to bring `capacity` (J/K) from start to end."""
    tau = capacity / ua
    top = ambient + steam * hfg / ua                 # temperature it would approach
    t = tau * math.log((top - start) / (top - end))
    return t, steam * t


def cool(start, ambient, tau, t):
    return ambient + (start - ambient) * math.exp(-t / tau)
# [end: warm]


def stepped(capacity, ua, steam, hfg, start, end, ambient, dt=0.05):
    """The same by small steps of time: second route."""
    temp, t = start, 0.0
    while temp < end:
        temp += dt * (steam * hfg - ua * (temp - ambient)) / capacity
        t += dt
    return t


def bare_area():
    r1 = RI + WALL
    return 2 * math.pi * r1 * LEN + 2 * math.pi * r1**2


# [start: bare]
def bare_run(capacity, emittance, power, start, seconds=None, dt=1.0):
    """Bare chamber by steps: coefficient recalculated at every temperature.
    Heating with `power` (W) until TS, or cooling (power 0) for `seconds`. -> time, temperature."""
    temp, t = start, 0.0
    while (t < seconds) if seconds is not None else (temp < TS):
        loss = outside(temp, TA, 2 * (RI + WALL), emittance) * bare_area() * (temp - TA)
        temp += dt * (power - loss) / capacity
        t += dt
    return t, temp
# [end: bare]


def main():
    s = saturated(t=TS)
    hfg = s.hfg * 1000
    m0 = shell_mass()
    mass = round(m0 + EXTRA)
    vol = math.pi * RI**2 * LEN
    out = [f"shell {m0:.1f} kg + {EXTRA:.0f} = {mass} kg; volume {vol:.4f} m3;"
           f" steam inside {vol / s.vg:.3f} kg",
           f"hfg(134 C) = {s.hfg:.1f} kJ/kg, k wool = {KW:.4f}, h outside = {H:.0f}"]
    r1 = RI + WALL
    r2 = r1 + .05
    side = 2 * math.pi * LEN / (math.log(r2 / r1) / KW + 1 / (H * r2))
    out += [f"base: ln = {math.log(r2 / r1):.5f}, side {side:.4f} W/K,"
            f" ends {loss_coefficient(.05) - side:.4f} W/K"]

    def case(name, t=.05, load=20.0, start=20.0, steam=SUPPLY, extra=0.0):
        c = (mass + load) * CS
        ua = loss_coefficient(t) + extra
        q = c * (TS - start)
        sec, kg = warm_up(c, ua, steam / 3600, hfg, start, TS, TA)
        lost = ua * (TS - TA)
        day = lost * 10 * 3600 / hfg
        out.append(f"{name:22s} {q / 1e6:6.2f} {q / hfg:7.2f} {kg:7.2f} {sec / 60:7.2f}"
                   f" {ua:7.3f} {lost:7.0f} {day:7.2f}")
        return q, kg, sec, ua, lost, c, day

    out.append("case                    Q(MJ)  Q/hfg  steam   t(min)    UA    loss W  kg/10h")
    base = case("base")
    for label, eps in (("bare, shiny 0.12", .12), ("bare, painted 0.93", .93)):
        c = (mass + 20) * CS
        sec, _ = bare_run(c, eps, SUPPLY / 3600 * hfg, 20.0, dt=.05)
        lost = outside(TS, TA, 2 * r1, eps) * bare_area() * (TS - TA)
        out.append(f"{label:22s} {c * 114 / 1e6:6.2f} {c * 114 / hfg:7.2f} {SUPPLY * sec / 3600:7.2f}"
                   f" {sec / 60:7.2f} {lost / 114:7.3f} {lost:7.0f} {lost * 36000 / hfg:7.2f}")
    case("no insulation, h = 8", t=0)
    end = math.pi * r1**2
    door = end * H - end / (.05 / KW + 1 / H)          # one end bare (h = 8) instead of insulated
    case("one end (door) bare", extra=door)
    case("insulation 25 mm", t=.025)
    case("insulation 100 mm", t=.10)
    case("load 5 kg", load=5)
    case("load 40 kg", load=40)
    case("start 5 C", start=5)
    case("steam 15 kg/h", steam=15)
    case("steam 60 kg/h", steam=60)
    q, kg, sec, ua, lost, c, day = base
    tau = c / ua
    # the chamber alone cools overnight
    c0 = mass * CS
    out += [f"base: C = {c / 1000:.2f} kJ/K, C/UA = {tau:.0f} s = {tau / 3600:.2f} h,"
            f" top temperature {TA + SUPPLY / 3600 * hfg / ua:.0f} C",
            f"base by small steps: {stepped(c, ua, SUPPLY / 3600, hfg, 20, TS, TA):.1f} s"
            f" against {sec:.1f} s",
            f"heat lost during warm-up: {(kg * hfg - q) / 1e3:.1f} kJ ="
            f" {100 * (kg * hfg - q) / (kg * hfg):.2f} % of the steam heat",
            f"supply power {SUPPLY / 3600 * hfg / 1000:.2f} kW"]
    for t in (0.0, .05):
        u = loss_coefficient(t)
        th = c0 / u
        t12, t1 = cool(TS, TA, th, 12 * 3600), cool(TS, TA, th, 3600)
        out.append(f"empty chamber, insulation {1000 * t:.0f} mm: tau = {th / 3600:.2f} h;"
                   f" after 1 h {t1:.1f} C, after 12 h {t12:.1f} C")
        if t:
            morning = t12
    case(f"start warm, {morning:.1f} C", start=morning)
    # bare chamber at night, coefficient recalculated; door bare; mornings with a cold load of 20 kg
    for eps in (.12, .93):
        out.append(f"empty bare chamber, emittance {eps}: after 1 h {bare_run(c0, eps, 0, TS, 3600)[1]:.1f} C,"
                   f" after 12 h {bare_run(c0, eps, 0, TS, 43200)[1]:.1f} C")
    ud = loss_coefficient(.05) + door
    out.append(f"door bare: end area {end:.4f} m2, UA = {ud:.3f} W/K, loss {ud * 114:.0f} W,"
               f" C/UA = {c0 / ud / 3600:.2f} h, after 12 h {cool(TS, TA, c0 / ud, 43200):.1f} C")
    for label, u in (("50 mm", loss_coefficient(.05)), ("100 mm", loss_coefficient(.10)), ("50 mm, door bare", ud)):
        tm = cool(TS, TA, c0 / u, 43200)
        need = c0 * (TS - tm) + 20 * CS * 114
        out.append(f"morning, {label}: chamber {tm:.1f} C, load 20 C: {need / 1e6:.2f} MJ,"
                   f" {need / (SUPPLY / 3600 * hfg) / 60:.2f} min; saved {c0 * (tm - 20) / hfg:.2f} kg")
    # condensate leaves at metal temperature: heat per kg = hg(134) - hf(T)
    n, m = 1000, 0.0
    for i in range(n):
        tm = 20 + (i + .5) * 114 / n
        m += c * 114 / n / ((s.hg - liquid(s.p, tm).h) * 1000)
    out.append(f"steam if condensate leaves at metal temperature: {m:.3f} kg"
               f" against {q / hfg:.3f} kg")
    # surface area needed to pass the supply power, film coefficient 8000 W/m2K
    area = 2 * math.pi * RI * LEN + 2 * math.pi * RI**2
    drop = SUPPLY / 3600 * hfg / (8000 * area)
    out.append(f"inner surface {area:.3f} m2; drop across the film at 30 kg/h: {drop:.2f} K")
    # cotton: steam per kg and pore volume
    cc = constant("cotton_heat_capacity")
    w = cc * 114 / hfg
    pore = 1 / 200 - 1 / constant("density_cotton_fibre")
    out += [f"cotton: steam {w:.5f} kg per kg, volume {1000 * w * s.vg:.1f} L; pack holds"
            f" {1000 * pore:.2f} L; ratio {w * s.vg / pore:.1f}"]
    # example 1: hot-water tank
    cw = liquid(200, 80).cp * 1000
    mw = 500.0
    aw = math.pi * .8 * 1.05 + 2 * math.pi * .16
    out.append(f"tank volume {math.pi * .16 * 1.05:.4f} m3, 500 kg need {mw * liquid(200, 80).v:.4f} m3")
    for name, u in (("bare", 8.0), ("50 mm", 1 / (.05 / .040 + 1 / 8))):
        tw = mw * cw / (u * aw)
        out.append(f"tank 500 kg {name}: A = {aw:.3f}, cp = {cw:.0f}, U = {u:.4f}, tau = {tw / 3600:.2f} h,"
                   f" 12 h: {cool(80, 20, tw, 43200):.2f} C,"
                   f" lost {mw * cw * (80 - cool(80, 20, tw, 43200)) / 1e6:.2f} MJ")
    # exercise values
    for m1, st in ((8.0, 20.0),):
        out.append(f"8 kg steel, 20 -> 134 C: {m1 * CS * 114 / 1000:.1f} kJ,"
                   f" {1000 * m1 * CS * 114 / hfg:.1f} g condensate")
    peek_c = constant("peek_heat_capacity") * constant("peek_density")
    v = math.pi * .015**2 * .15
    out.append(f"rods: volume {1e6 * v:.1f} cm3; steel {v * RHO * CS * 114 / 1000:.1f} kJ,"
               f" PEEK {v * peek_c * 114 / 1000:.1f} kJ")
    # exercises and self-tests
    from ch05_transient import PEEK, STEEL, centre_time as ct
    out += [f"tray, heat per m2: PEEK 3 mm {PEEK[1] * .003 * PEEK[2] * 114 / 1000:.0f} kJ,"
            f" steel 1 mm {RHO * .001 * CS * 114 / 1000:.0f} kJ",
            f"tray, centre time: PEEK {ct('slab', PEEK, .0015, 8000, 1 / 114):.1f} s,"
            f" steel {ct('slab', STEEL, .0005, 8000, 1 / 114):.2f} s;"
            f" hollow handle 5 mm wall {ct('slab', PEEK, .0025, 8000, 1 / 114):.1f} s",
            f"15 kg/h for 10 min: {15 / 3600 * hfg * 600 / 1000:.0f} kJ, start"
            f" {134 - 15 / 3600 * hfg * 600 / c:.1f} C",
            f"heat left in the empty chamber at 50 C: {c0 * 30 / 1000:.0f} kJ ="
            f" {c0 * 30 / hfg:.2f} kg of steam"]
    wide = [x for x in out if len(x) > 78]
    out = [y for x in out for y in ([x] if x not in wide else [x[:x.rfind(' ', 0, 78)],
                                                              "     " + x[x.rfind(' ', 0, 78):]])]
    write_output(__file__, "d_warmup", out)
    with open(os.path.join(CSV, "ch05-warmup.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("min,l5,l20,l40\n")
        for i in range(0, 121):
            t = i * 6
            v = []
            for load in (5, 20, 40):
                cap = (mass + load) * CS
                top = TA + SUPPLY / 3600 * hfg / ua
                v.append(min(TS, top + (20 - top) * math.exp(-t * ua / cap)))
            fh.write(f"{t / 60:.2f}," + ",".join(f"{x:.3f}" for x in v) + "\n")
    with open(os.path.join(CSV, "ch05-cooling.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("h,shiny,painted,wool\n")
        hot = [TS, TS]
        for i in range(0, 121):
            x = i / 10
            fh.write(f"{x}," + ",".join(f"{v:.3f}" for v in (*hot, cool(TS, TA, c0 / loss_coefficient(.05), 3600 * x)))
                     + "\n")
            hot = [bare_run(c0, e, 0, v, 360)[1] for e, v in zip((.12, .93), hot)]
    from ch05_transient import COTTON, HS, PEEK, R, STEEL, centre_time
    th = 1 / 114
    rec = lambda v, u, n: dict(value=v, unit=u, note=n, tag="computed",               # noqa: E731
                               source="companion/ch05", retrieved="2026-12-25")
    base_note = "from 20 C into steam of 134 C until 133 C in the centre; h = 8000 W/(m2 K)"
    publish("ch05", {
        "centre_time_steel_rod_30mm": rec(round(centre_time("cylinder", STEEL, R, HS, th), 1), "s",
                                          "solid 304 rod, diameter 30 mm, " + base_note),
        "centre_time_peek_rod_30mm": rec(round(centre_time("cylinder", PEEK, R, HS, th), 0), "s",
                                         "solid PEEK rod, diameter 30 mm, " + base_note),
        "centre_time_cotton_pack_200mm_conduction_only": rec(
            round(centre_time("slab", COTTON, .1, 1e9, th) / 3600, 1), "h",
            "cotton pack 200 mm thick, 200 kg/m3, full of air, steam cannot enter; 20 to 133 C"),
        "steam_mass_per_mass_cotton_20_to_134C": rec(round(w, 4), "kg/kg",
                                                     "steam that condenses to heat dry cotton")})


if __name__ == "__main__":
    main()
