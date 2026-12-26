"""Chapter 39: numbers of the worked examples and exercises.

    python companion/ch39/ch39_answers.py
"""
from __future__ import annotations

import math
import textwrap

import ch39_loads as lo
import ch39_site as si
from ch39_loads import D, write_output
from steam import saturated


def main():
    w = lo.results()["w"]["service"]
    out = ["Chapter 39, worked examples and exercises", ""]
    gen = lo.weight(470)
    for place in ("herat", "kabul"):
        s = lo.results()["sds"][place]
        q = lo.quake(gen, s, 0.90, 0.60, 0.80)
        out.append(f"ex1 {place}: W {gen:.2f}, eh {q['eh']:.3f}, ev {q['ev']:.3f}, foot {q['foot']:.2f}, pull {q['pull']:.2f}, shear {q['shear']:.2f} kN")
    q = lo.quake(gen, lo.results()["sds"]["kabul"], 0.90, 0.90, 0.90)
    out.append(f"ex1 wide frame 0.9 x 0.9: pull {q['pull']:.2f} kN")
    di, wall = D("dialysis_loop_inside_diameter") / 1000, 1.5e-3
    beta, kappa = si.water_beta_kappa(18)
    c = si.pipe_compliance(di, wall)
    v = D("dialysis_loop_volume") / 1000
    rate = si.pressure_per_degree(18, di, wall)
    out += [f"ex2 beta {beta:.3e}, kappa {kappa:.3e}, pipe {c:.3e}, rate {rate:.0f} kPa/K, x0.8 K {rate * .8:.0f} kPa, "
            f"rest {500 - rate * .8:.0f} kPa,",
            f"    lost water {(500 - rate * .8) * 1000 * (kappa + c) * v * 1e6:.1f} mL"]
    out += [f"ex3 skid 2.60 long, corridors 1.60: greatest width {lo.corner_equal(1.6, 2.6):.3f}"]
    tank = lo.weight(5 * 998 + 250)
    out += [f"1 tank {tank:.2f} kN, one of three feet {tank / 3:.2f}"]
    out += ["2 feet gap 0.4: " + " ".join(f"{x:.2f}" for x in lo.four_feet(w, 20, .4))]
    out += [f"3 uniform, span 3.6: {lo.equivalent_uniform(w, 3.6, 1.3, 1.9):.2f} kPa"]
    n = lo.lashings(lo.results()["transport"], .8, .5, 4, 80)
    n4 = lo.lashings(lo.weight(2600), .8, .5, 4, 80)
    out += [f"e lesson, friction 0.5: {n:.2f}, x1.25 {1.25 * n:.2f}; exercise 4, 2600 kg ({lo.weight(2600):.2f} kN): {n4:.2f}, x1.25 {1.25 * n4:.2f}"]
    acts = dict(si.ACTIVITIES)
    acts["C"] = (9, ("A",))
    late = dict(si.ACTIVITIES)
    late["I"] = (15, ("F",))
    out += [f"6 end with C = 9: {si.network(acts)['L'][1]}, with I = 15: {si.network(late)['L'][1]}"]
    p = si.main_pipe()
    out += [f"7 span at slope 0.005: {si.greatest_span(p['w'], si.E_S * p['inertia'], .005):.2f} m"]
    dt = saturated(p=400).t - D("room_temperature")
    dl = si.expansion(12, dt)
    out += [f"8 dT {dt:.1f} K, dL {1000 * dl:.1f} mm, leg {si.leg_length(si.PIPE_OD, dl, si.STRESS_LIMIT):.2f} m"]
    for a in (10, 16):
        core = si.COPPER * 70 / a * si.HOT
        loop = si.SOURCE + 2 * core
        out.append(f"9 {a} mm2, 70 m: core {core:.4f}, loop {loop:.3f} ohm, {si.CMIN * si.U0 / loop:.0f} A")
    out += [f"11 heating 20 to 30 C, mean rate at 25 C {si.pressure_per_degree(25, .0348, si.WALL):.0f} kPa/K"]
    out += [f"12 fan 200 L/min, 10 to 20 percent oxygen: {.957 / .2 * math.log((.209 - .10) / (.209 - .20)):.1f} min"]
    out += [f"13 0.99^30 = {.99**30:.3f}, of 20 packs {20 * .99**30:.1f}"]
    out += ["", "numbers printed in the lessons and self-tests"]
    out += [f"a3 dry with full chamber: {lo.masses()['dry'] + 998 * .957:.0f} kg, {lo.weight(lo.masses()['dry'] + 998 * .957):.1f} kN"]
    d = D("rinse_loop_inside_diameter") / 1000
    area = math.pi / 4 * d * d
    out += [f"p rinse loop: flow {D('rinse_loop_flow'):.2f} m3/h, velocity {D('rinse_loop_flow') / 3600 / area:.2f} m/s; "
            f"flushing at 1.5 m/s needs {1.5 * area * 3600:.1f} m3/h"]
    f = si.fault(.05)
    out += [f"m3 joint 0.05 ohm: loop {f['loop']:.3f} ohm, {f['current']:.0f} A"]
    heat = si.room_heat()
    out += [f"i heat of the rooms (machines, branches, loads) {[round(x, 3) for x in heat]} kW"]
    out += [f"o air energy lifts the machine {si.air_energy(.114, 1.0907e6, .0907e6) / 1000 / w:.1f} m; "
            f"heating 20 to 22 C raises by {2 * si.pressure_per_degree(21, d, si.WALL):.0f} kPa"]
    out += [f"ex3 centre 0.10 m off: {w / 4 * (1 + .2 / 1.3):.2f} kN; n rate factor {10 ** -.75:.2f}; s 0.97^20 {.97 ** 20:.2f}"]
    write_output(__file__, "c_answers", [x for s in out for x in textwrap.wrap(s, 76, subsequent_indent="    ") or [s]])


if __name__ == "__main__":
    main()
