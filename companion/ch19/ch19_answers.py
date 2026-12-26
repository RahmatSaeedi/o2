"""Chapter 19: worked examples and exercises.

    python companion/ch19/ch19_answers.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ch19_cycle import D, admission, cycle, jacket, saturated, wet, write_output       # noqa: E402
from ch19_checks import CW, dried, dryable, liquid, ratio, ratio_formula                                                # noqa: E402
from ch19_profile import STEP, series, steady, together, utilities                      # noqa: E402


def main():
    h = wet(350, .96)
    s1, s2 = saturated(p=8), saturated(p=160)
    q = 20 * .5 * .6 * (s2.t - 20)
    f, c = admission(.30, 8, 160, h.h, q)
    out = [f"example 1: h_in {h.h:.1f}; 8 kPa vg {s1.vg:.3f} hg {s1.hg:.1f}; 160 kPa t {s2.t:.2f} vg {s2.vg:.4f} hg {s2.hg:.1f} hf {s2.hf:.1f}",
           f"  u1 {s1.hg - 8 * s1.vg:.1f} u2 {s2.hg - 160 * s2.vg:.1f}; m1 {.3 / s1.vg:.4f} m2 {.3 / s2.vg:.4f}; Q {q:.1f}",
           f"  fill {f:.4f} cond {c:.4f} total {f + c:.4f} kg; in 1 min {60 * (f + c):.1f} kg/h; heat term alone {q / (h.h - s2.hf):.4f}"]
    for p in (3, 5, 10):
        t_low, e = dryable(p)[3], dryable(p)[1]
        x = CW * (134 - t_low) * e / (134 - t_low)
        out.append(f"example 2: {p} kPa, 125 g on 5 kg: steps {1000 * dried(2.5, .125, p):.1f} g, formula "
                   f"{1000 * (2.5 / CW + .125) * (1 - math.exp(-x)):.1f} g")
    out.append(f"ex 2: chamber steam per unit, 4 units {cycle(units=4)['steam'] / 4:.3f}, 8 units {cycle()['steam'] / 8:.3f} kg")
    a, b = saturated(p=5), saturated(p=130)
    out += [f"example 3: interval {1 + 3 * 3 + 3} min",
            f"ex 1: 0.6 m3: {.6 / a.vg:.4f} -> {.6 / b.vg:.4f}, fill {.6 / b.vg - .6 / a.vg:.4f} kg (vg {a.vg:.3f} {b.vg:.4f})",
            f"ex 3: h_in - hl {D('supply_enthalpy') - saturated(t=134).hf:.1f}, hfg {saturated(t=134).hfg:.1f}, ratio "
            f"{saturated(t=134).hfg / (D('supply_enthalpy') - saturated(t=134).hf):.4f}"]
    out.append(f"ex 4: ratio at 121 C and 10 kPa {ratio(10, 121):.3f}, formula {ratio_formula(10, 121):.3f}")
    m1 = cycle()["rows"][0]["steam"]
    j = jacket()
    out.append(f"ex 5: pulse in 1 min {m1 * 60 + j['flow']:.1f}; in 3 min {m1 * 20 + j['flow']:.1f}, second pulse "
               f"{cycle()['rows'][1]['steam'] * 40 + j['flow']:.1f} kg/h")
    r2 = j["r1"] + .025
    ins = math.log(r2 / j["r1"]) / (2 * math.pi * .045 * 1.35)
    air = 1 / (10 * 2 * math.pi * r2 * 1.35)
    side = 112 / (ins + air)
    out.append(f"ex 6: 25 mm: R {ins:.4f} + {air:.4f}, side {side:.0f} W, loss {side + j['doors'] * 1000:.0f} W, flow "
               f"{(side / 1000 + j['doors']) * 3600 / (D('supply_enthalpy') - saturated(t=134).hf):.2f} kg/h")
    u = utilities()
    out.append(f"ex 7: heat {u['heat_v'] + u['heat_l']:.0f} kJ, water at 10 C {(u['heat_v'] + u['heat_l']) / (4.186 * 50):.1f} L")
    pk = D("atmospheric_pressure_kabul")
    out.append(f"ex 8: gauge {saturated(t=134).p - pk:.1f} kPa; at 213.45 gauge: {saturated(p=213.45 + pk).t:.2f} C")
    out.append("ex 9: four machines, 5 min: " + " ".join(f"{x:.1f}" for x in steady(4, 5)))
    cc = liquid(300, 121).h - saturated(p=D("atmospheric_pressure")).hf
    out.append(f"ex 10: {cc:.1f} kJ/kg, hfg {saturated(p=D('atmospheric_pressure')).hfg:.1f}")
    write_output(__file__, "f_answers", [x for t in out for x in _wrap(t)])


def _wrap(t):
    if len(t) < 79:
        return [t]
    i = t.rfind(" ", 0, 78)
    return [t[:i], "     " + t[i:]]


if __name__ == "__main__":
    main()
