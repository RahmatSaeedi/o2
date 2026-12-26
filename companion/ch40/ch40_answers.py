"""Chapter 40: numbers of the worked examples, exercises and answers.

    python companion/ch40/ch40_answers.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import steam  # noqa: E402
import ch40_steam as S  # noqa: E402
import ch40_water as W  # noqa: E402
from bookdata import read, write_output  # noqa: E402


def clinic(together):
    """One generator 60 kg/h, 200 kg water, 700 kPa abs, dry steam, feed 80 C; pulse 2.0 kg in 2 min."""
    s = steam.saturated(p=700)
    hw = steam.liquid(101.325, 80).h
    flow = together * 2.0 / 2 * 60
    short = (flow - 60) * 2 / 60
    h = s.hf - short * (s.hg - hw) / 200
    lo, hi = 100.0, 700.0
    for _ in range(50):
        p = (lo + hi) / 2
        lo, hi = (p, hi) if steam.saturated(p=p).hf < h else (lo, p)
    return s.hf, s.hg, hw, flow, short, h, p


def revised_low(generators, band=20.0, machines=5, gap=14.0):
    """(lowest pressure kPa, highest flow kg/h) with four evacuations and DN25 lines, starts `gap` min apart.

    band: kPa below 800 in which the heater power goes from full to zero; 0 is full power as in ch40_steam."""
    m, d = read("revised_steam", "steam_admission_masses"), S.d
    spans, t = [], 0.0
    for kg in m[:3]:
        t += d("evacuation_time")
        spans.append((t, t + d("pulse_time"), kg / d("pulse_time") * 60))
        t += d("pulse_time")
    t += d("evacuation_time")
    spans.append((t, t + d("heating_time"), m[3] / d("heating_time") * 60))
    base = machines * S.JACKET + read("revised_steam", "steam_line_condensate")
    h = S.S0.hf
    p, low, peak, water = S.P0, S.P0, 0.0, generators * S.WATER
    for s in range(-3600, int((gap * (machines - 1) + 25) * 60)):      # one quiet hour first
        now = s / 60
        flow = base + sum(q for k in range(machines) for a, b, q in spans if a <= now - k * gap < b)
        share = min(1.0, max(0.0, (S.P0 - p) / band)) if band else 1.0
        h = min(S.S0.hf, h + (generators * S.Q_ONE * share - flow / 3600 * (S.H_STEAM - S.H_FEED)) / water)
        p = S.pressure_of(h)
        low, peak = min(low, p), max(peak, flow)
    return low, peak


def revised():
    """Lines of the revised values that stand beside the first design."""
    say = ["", "revised design beside the first design"]
    for g in (2, 3):
        (a, w), (b, _) = revised_low(g), revised_low(g, 0)
        short = (w - g * S.CAPACITY) * 1.5 / 60
        say.append(f"four evacuations, {g} generators: {w:.0f} kg/h, short {short:.2f} kg; lowest {a:.0f} kPa, "
                   f"full heater power {b:.0f} kPa")
    metal, _, one, pipe, *_ = S.warm_up()
    whole = read("revised_vessel", "sterilizer_cold_start_steam_bound")
    need = 4 * whole + pipe
    say.append(f"whole vessel {whole:.1f} kg ({one / metal * 1401:.1f} for 1401 kg), four and lines {need:.0f} kg: "
               f"{need / 80:.1f} h with 2, {need / 120:.1f} h with 3 generators")
    back = read("revised_water", "filter_backwash_flow")
    say.append(f"backwash of one filter 0.60 m: {back:.1f} m3/h = {back * 1000 / 60:.0f} L/min "
               f"(by hand {50 * math.pi / 4 * .6 ** 2:.1f})")
    say.append(f"before a reducing valve that supplies {read('revised_steam', 'sterilizer_supply_pressure'):.0f} kPa: "
               f"needed {read('revised_steam', 'pressure_needed_before_valve'):.0f} kPa")
    flow = S.follow([0.0, 10.0])["wanted"]
    say.append(f"main {flow:.0f} kg/h at the generators, {flow - S.LINE:.0f} to the machines")
    return say


def main():
    say = ["clinic: n, hf, hg, hw, flow, shortage, h, p"]
    for n in (1, 2, 3):
        say.append(f"{n}  " + "  ".join(f"{x:.2f}" for x in clinic(n)))
    l, w, x = W.separate(1.10, 0.80, 0.62)
    g, hole = W.leak(l / 5)
    say += [f"vacuum 1.10 0.80 0.62: leak {l:.3f} per 5 min, water {w:.3f}, x {x:.2f}",
            f"hole {hole:.2f} mm, {g:.2f} g/min"]
    base = W.permeability(W.ro(18), 18)
    r = W.ro(14, .92)
    say += [f"RO at 14 C: p {r['pressure']:.3f}, NDP {W.driving(r, 14):.3f}, TCF {W.temperature_factor(14):.4f}",
            f"A ratio {W.permeability(r, 14) / base:.3f}"]
    n = math.log(0.05) / math.log(0.98)
    say += [f"runs for 0.02 with 95 %: {n:.1f}", f"allowed shortage, 3 generators {S.allowed_shortage(3):.2f} kg",
            f"shear at 5.0 m3/h: {3.94 * (5.0 / 4.0545) ** 1.75:.2f} Pa",
            f"fills 20 -> 0.1, 10 % left: {W.fills_needed(20, .1, .1)}; log {math.log(200) / math.log(10):.2f}",
            f"tank test 5 mm, 2 %: {math.sqrt(2) * .005 * 5 / (.02 * 1.47):.2f} h",
            f"balance 1.70 1.20 0.40: {1.7 - 1.2 - .4:.2f}, 2u {.04 * math.sqrt(1.7 ** 2 + 1.2 ** 2 + .4 ** 2):.3f}"]
    tight = [10.0 * i for i in range(4)]
    for u in (0, 8):
        r = S.follow(tight, masses=S.admissions(u))
        say.append(f"every 10 min, {u} units: low {r['low']:.0f} kPa, shortage {r['shortage']:.2f} kg")
    say += ["", "numbers printed in the lessons"]
    say.append("h_l at 500 to 750 kPa: " + " ".join(f"{steam.saturated(p=q).hf:.1f}" for q in range(500, 751, 50)))
    one = S.follow([0.0], 1)
    for name, short, gen in (("one", 1.80, 2), ("one, one generator", one["shortage"], 1)):
        h = S.S0.hf - short * (S.H_STEAM - S.H_FEED) / (gen * S.WATER)
        say.append(f"{name}: short {short:.2f} kg, h {h:.1f}, p {S.pressure_of(h):.0f} kPa")
    main_ = math.sqrt(694 ** 2 - S.K_MAIN * 207 ** 2)
    say.append(f"end of main {main_:.0f}, before the valve {math.sqrt(main_ ** 2 - S.K_BRANCH * 143 ** 2):.0f} kPa")
    tw, main_kg = S.warm_up()[4] * 60, S.d("steam_main_warm_up_condensate")
    say.append(f"generator {tw:.0f} s; main in 1 min {main_kg * 60:.0f} kg/h, in 30 min {main_kg * 2:.1f} kg/h")
    for t_, a_ in ((18, 1), (11, 1), (11, .85), (14, .92)):
        q = W.ro(t_, a_)
        dpi = q["pressure"] - q["drop"] / 2 - 0.05 - W.driving(q, t_)
        say.append(f"RO {t_} C, {a_}: osmotic difference {dpi:.3f} MPa, A {W.permeability(q, t_):.1f}")
    u = math.sqrt(.02 ** 2 + .013 ** 2 + .019 ** 2)
    say.append(f"pressure part {.01 / .791:.3f}, temperature part {3020 * .5 / 284.15 ** 2:.3f}; "
               f"ratio of two values: u {u * math.sqrt(2):.3f}, 2u {2 * u * math.sqrt(2):.3f}")
    say.append(f"u(A)/A {u:.3f}; mean flux {1200 / 64.8:.1f}")
    say += revised()
    write_output(__file__, "c_answers", S.fit(say))


if __name__ == "__main__":
    main()
