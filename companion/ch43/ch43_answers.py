"""Chapter 43: numbers of the worked examples, exercises and answers."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "design")]
import steam                                    # noqa: E402
from bookdata import read, write_output         # noqa: E402
from ch43 import ch43_plant as P                # noqa: E402
from ch43 import ch43_steam as S                # noqa: E402

D = lambda key: read("design", key)             # noqa: E731


def apparent(p, drop, y, tds, t):
    """A and B at 25 C from one line of the log (same formulas as ch43_plant.normal)."""
    cf, pi = D("first_pass_feed_tds"), P.PI
    mean = cf * -math.log(1 - y) / y
    ndp = p - drop / 2 - 0.05 - pi * (mean - tds)
    tcf, j = P.temperature_factor(t), D("first_pass_mean_flux")
    return mean, tcf, ndp, j / tcf / ndp, j * tds / tcf / (mean - tds)


def main():
    cold, warm, cap = S.masses(door_start=22), S.masses(), S.healthy_capacity()
    out = ["EXAMPLE 1 first pulse kg: warm %.2f cold %.2f; time %.2f min" % (warm[0], cold[0], 60 * cold[0] / cap),
           "all cold phases " + " ".join(f"{60 * m / cap:.2f}" for m in cold)]
    s = steam.saturated(p=150)
    q = D("door_heat_capacity") * 0.7 * (90 - 22)
    out += [f"h_in - h_l {D('supply_enthalpy') - s.hf:.1f}; extra heat {q:.0f} kJ; extra steam {q / (D('supply_enthalpy') - s.hf):.2f} kg"]
    y = 1.2 / 1.9
    out += ["EXAMPLE 2 mean, tcf, ndp, A, B"]
    for row in ((1.184, 0.0517, y, 16.0, 10.0), (1.15, 0.0517, y, 24.0, 18.0)):
        out += ["  " + " ".join(f"{x:.4f}" for x in apparent(*row))]
    a, b = apparent(1.184, 0.0517, y, 16.0, 10.0), apparent(1.15, 0.0517, y, 24.0, 18.0)
    out += [f"  ratios A {b[3] / a[3]:.3f} B {b[4] / a[4]:.3f}"]
    out += [f"  salt passage {b[4] / a[4] / (b[3] / a[3]):.3f}; direct {24 / 16 * b[2] / a[2]:.3f}; "
            f"healthy pressure at 18 C {b[2] and a[2] * a[1] / b[1] + 0.0517 / 2 + 0.05 + P.PI * (b[0] - 24):.3f} MPa"]
    out += ["  belief in the valve if reading errors are 0.10 0.20 0.40: "
            + " ".join(f"{S.update(S.PRIOR, [e, .95, .95])[0]:.2f}" for e in (.1, .2, .4))]
    per_m = S.flooded_branch()[4]
    out += [f"EXAMPLE 3 main: {28.552 * 12 * 3.6 / steam.saturated(p=800).hfg:.3f} kg/h, 12 m holds {12 * per_m:.2f} kg"]
    m = D("steam_pulse_masses") + [D("steam_heating_mass")]
    t = [60 * x / 100 for x in m]
    out += ["EX 1 times " + " ".join(f"{x:.2f}" for x in t) + f" extra {sum(S.phase_times(m, 100)) - 9.5:.2f}"]
    out += [f"   limit without delay in heating {60 * m[3] / 5:.1f} kg/h; second pulse {60 * m[1] / 1.5:.1f}"]
    out += ["EX 3 " + " ".join(f"{x:.3f}" for x in S.update([0.7, 0.3], [0.1, 0.9]))]
    p, c = [0.5, 0.3, 0.2], [60, 10, 5]
    out += [f"EX 4 {S.expected_time(p, c, [2, 1, 0]):.1f} against {S.expected_time(p, c, [0, 1, 2]):.1f}"]
    r = S.pair(150, 108.0)
    out += [f"EX 5 Tsat(150) {r['t_sat']:.2f} Psat(108) {r['p_steam']:.1f} air {r['air']:.1f} share {r['share']:.3f}"]
    out += [f"EX 6 limit at 40 kPa {S.drying(40)[2]:.3f}, T {steam.t_sat(40):.1f}, simple {(134 - steam.t_sat(40)) / 112:.3f}"]
    base = D("steam_line_condensate") + 4 * D("jacket_steam_flow")
    out += [f"EX 7 base {base:.2f}; capacity at 20 kPa/min {20 * P.storage() * 60 + base:.1f} kg/h"]
    out += [f"EX 8 leak {1000 * P.leak_from_salt(1.2, 36.0, 16.0, 1018.0):.1f} L/h"]
    out += [f"EX 9 samples {math.log(0.05) / math.log(0.9):.1f}"]
    out += [f"EX 10 {(15 / 960) ** 3:.2e}  text {(10 / 1440) ** 3:.2e}  two of day {(10 / 960) ** 3:.2e}"]
    wet = 1 - (1 - 0.1 * 0.2) * (1 - 0.01) ** 2
    out += [f"TREE and {0.1 * 0.2:.3f} liquid water {wet:.4f} top {1 - (1 - wet) * (1 - 0.05) * (1 - 0.03):.4f}"]
    out += [f"flow per psi at 304: {S.psi(304.2 / 400):.3f}; F0 per min {10 ** ((134 - 121.1) / 10):.1f} {10 ** ((132 - 121.1) / 10):.1f}"]
    write_output(__file__, "z_answers", out)


if __name__ == "__main__":
    main()
