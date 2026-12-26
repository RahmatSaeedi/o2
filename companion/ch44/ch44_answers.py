"""Chapter 44: worked examples and answers of the exercises.

    python companion/ch44/ch44_answers.py
"""
from __future__ import annotations

import math
import textwrap

import ch44_cost as co
import ch44_safety as sa
import ch44_service as se
from bookdata import write_output

d = co.d


def test_interval(lam, outage):
    """Best interval (years) between two proof tests when each test bypasses the protection for `outage` years."""
    return math.sqrt(2 * outage / lam), math.sqrt(2 * lam * outage)


def rising_factor(i, e, n):
    """Present worth of a yearly payment that grows by e; the first payment is (1 + e)."""
    return n if i == e else (1 + e) / (i - e) * (1 - ((1 + e) / (1 + i)) ** n)


def pump_saving(power, hours, eta, better=0.65):
    """Yearly energy of the first-pass pump and what a pump of the better efficiency saves (kWh, kWh)."""
    e = power * hours * co.quantities()["ratio"] * co.DAYS
    return e, e * (1 - eta / better)


def pump_cases():
    w = lambda key: co.read("revised_water", key)                                    # noqa: E731
    return {"first design": (d("first_pass_pump_power"), d("first_pass_run_hours_design_day"), d("high_pressure_pump_efficiency")),
            "revised": (w("first_pass_pump_power"), w("first_pass_run_hours_design_day"), w("high_pressure_pump_efficiency"))}


def report():
    out = ["Example 1: clinic, 3000 h between failures"]
    f10 = co.factor(0.08, 10)
    out.append(f"  factor 10 years {f10:.4f}; 6000 USD = {6000 / f10:.0f}, 2500 USD = {2500 / f10:.0f} USD/a")
    rows = {}
    for name, r, m in (("today", 3, 12), ("tank", 9, 12), ("parts", 3, 4)):
        rows[name] = se.interruptions(3000, m, r)
        out.append(f"  {name:6s} {rows[name][1]:.4f} {rows[name][2]:.3f} stops/a {rows[name][3]:.2f} h/a")
    for name, c in (("tank", 6000), ("parts", 2500)):
        out.append(f"  {name} break-even {c / f10 / (rows['today'][3] - rows[name][3]):.1f} USD/h")
    out.append("Example 2: first-pass pump, better efficiency 0.65, 900 USD more")
    for name, case in pump_cases().items():
        e, s = pump_saving(*case)
        out.append(f"  {name}: {case[0]:.4f} kW x {case[1]:.2f} h, efficiency {case[2]:.4f}; energy {e:.0f} kWh/a, saving {s:.0f} kWh/a = "
                   f"{s * co.PE:.1f} USD/a, worth {s * co.PE * f10:.0f} USD; break-even price {900 / f10 / s:.4f} USD/kWh")
    tau = 2 / 8760
    t, u = test_interval(0.02, tau)
    out += ["Example 3: test interval, 2 h bypass at each test",
            f"  best {t:.4f} a = {t * 365:.0f} d; unready share {u:.5f}; yearly test {0.01 + tau:.5f}; "
            f"weekly test {0.02 / 104 + 52 * tau:.5f}"]
    a = math.pi / 4 * 0.36
    out += ["Exercises", f"  1: area {a:.4f} m2, {2 * a:.3f} kN, {2 * a * 1000 / sa.G:.0f} kg"]
    chi, w = sa.expansion(650, "water")
    from steam import saturated
    s1, s0 = saturated(p=650), saturated(p=sa.PATM)
    out.append(f"  2: s1 {s1.sf:.4f} sl {s0.sf:.4f} sv {s0.sg:.4f}; u1 {s1.hf - 650 * s1.vf:.2f} ul {s0.hf - sa.PATM * s0.vf:.2f} "
               f"uv {s0.hg - sa.PATM * s0.vg:.1f}; v1 {s1.vf:.6f} vl {s0.vf:.6f} vv {s0.vg:.4f}")
    out.append(f"     chi {chi:.4f}, W {w:.2f} kJ/kg, 150 kg {150 * w:.0f} kJ, share of 800 kPa {w / sa.generator_energy()[1]:.3f}")
    out.append(f"  3: independent {0.02 ** 2:.5f}; common share {(0.95 * 0.02) ** 2 + 0.05 * 0.02:.6f}, "
               f"ratio {((0.95 * 0.02) ** 2 + 0.001) / 0.0004:.2f}")
    r = rising_factor(0.08, 0.03, 20)
    el = co.quantities()["year"] * co.PE
    out.append(f"  4: factor {r:.3f} against {co.factor(0.08, 20):.3f}; electricity {el * r:.0f} USD, more {el * (r - co.factor(0.08, 20)):.0f}")
    out.append(f"  5: capacity {1.5 * d('cycles_design_year_mean'):.2f}/d = {1.5 * d('cycles_design_year_mean') / d('cycles_per_sterilizer_day'):.2f} machines")
    fa, fb, _ = co.fit([100, 150, 200], [340, 425, 495])
    out.append(f"  6: {fa:.1f} + {fb:.3f} n; at 120: {fa + 120 * fb:.1f}, residual {400 - fa - 120 * fb:.1f}")
    heat = d("steam_electric_energy_design_day") * d("generator_electric_efficiency") * co.quantities()["ratio"] * co.DAYS
    for n, price, mf, eta in (("A", 30000, 0.06, 0.93), ("B", 36000, 0.04, 0.97)):
        y = heat / eta * co.PE + mf * price
        out.append(f"  7: {n} heat {heat:.0f} kWh, electricity {heat / eta * co.PE:.0f}, upkeep {mf * price:.0f}, "
                   f"yearly {y:.0f}, life {price + co.factor(0.08, 20) * y:.0f}")
    soft = d("softened_water_to_ro_design_day") / d("first_pass_run_hours_design_day")
    out.append(f"  8: soft water to the first pass {soft:.3f} m3/h; {d('raw_hardness') * soft * 8 / 1000:.2f} kg CaCO3 in 8 h; softened "
               f"{d('softener_leakage') * soft * 8 / 1000:.3f}")
    for cover in (0.95, 0.99):
        out.append(f"  9: mean 1.6, cover {cover}: {se.poisson_stock(1.6, cover)}")
    out.append(f"  10: seal water at 35 C {saturated(t=35).p:.2f} kPa; drying 5 min less {13741 * 5 / 60 * 3 * 0.1:.0f} USD/a")
    return out


def main():
    write_output(__file__, "answers", [w for s in report() for w in textwrap.wrap(s, 78, subsequent_indent="    ")])


if __name__ == "__main__":
    main()
