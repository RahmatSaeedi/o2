"""Chapter 31: two passes in series, carbon beds, CO2 and conductivity, samples, tank.

    python companion/ch31/ch31_quality.py     # writes expected/*.txt
"""
from __future__ import annotations

import functools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, read, write_output  # noqa: E402
from ch31_loop import table, wrap  # noqa: E402


@functools.lru_cache(None)
def D(key):
    return read("design", key)


# mg/L, public guideline that prints the limits of the standard (ukkidney2016water, table 1 and 2)
LIMIT = {"sodium": 70.0, "sulfate": 100.0, "nitrate as N": 2.0, "fluoride": 0.2, "potassium": 8.0,
         "calcium": 2.0, "magnesium": 4.0}


def softened():
    """Ions after the softener: hardness ions replaced by the same charge of sodium."""
    keep = D("softener_leakage") / D("raw_hardness")
    na = D("raw_sodium") + 2 * (1 - keep) * (D("raw_calcium") / 40.078 + D("raw_magnesium") / 24.305) * 22.990
    return {"sodium": na, "sulfate": D("raw_sulfate"), "nitrate as N": D("raw_nitrate") * 14.007 / 62.004,
            "fluoride": D("raw_fluoride"), "potassium": D("raw_potassium"),
            "calcium": D("raw_calcium") * keep, "magnesium": D("raw_magnesium") * keep}


# [start: carbon]
def after_bed(c0, k, minutes):
    """First-order removal in plug flow; k in 1/min, empty-bed time in minutes."""
    return c0 * math.exp(-k * minutes)


def contact(litres, flow):
    return litres / 1000 / flow * 60
# [end: carbon]


K1 = 10 ** -6.35                                  # mol/L, CO2 = H+ + HCO3-, 25 C
LAMBDA = {"Na": 50.1, "Cl": 76.3, "H": 349.8, "HCO3": 44.5}
# softened water: mg/L, molar mass, charge, conductivity per equivalent at 25 C, S cm2/mol (recalled values)
MORE = {"sodium": (22.990, 1, 50.1), "potassium": (39.098, 1, 73.5), "calcium": (40.078, 2, 59.5),
        "magnesium": (24.305, 2, 53.1), "bicarbonate": (61.017, 1, 44.5), "sulfate": (96.06, 2, 80.0),
        "chloride": (35.453, 1, 76.3), "nitrate": (62.004, 1, 71.4), "fluoride": (18.998, 1, 55.4)}


def salt_conductivity(mg):
    """uS/cm of a dilute NaCl solution, mg/L."""
    return mg / constant("molar_mass_sodium_chloride") * (LAMBDA["Na"] + LAMBDA["Cl"])


def co2_conductivity(mg):
    """(H+ in mol/L, uS/cm) of dissolved CO2 in otherwise pure water."""
    c = mg / 44.01 / 1000
    h = (-K1 + math.sqrt(K1 * K1 + 4 * K1 * c)) / 2
    return h, h * 1000 * (LAMBDA["H"] + LAMBDA["HCO3"])


def ion_parts():
    """uS/cm of each ion of the softened water (dilute limit)."""
    c = {**softened(), "bicarbonate": D("raw_bicarbonate"), "chloride": D("raw_chloride"), "nitrate": D("raw_nitrate")}
    return {k: (c[k], c[k] / m, z * c[k] / m * lam) for k, (m, z, lam) in MORE.items()}


def ion_conductivity(mg):
    """uS/cm of permeate whose dissolved solids have the proportions of the softened water."""
    return mg * sum(p[2] for p in ion_parts().values()) / D("softened_tds")


# [start: gas]
def gas_part(salt, co2):
    """(HCO3 from the salt, H+, both mol/L; uS/cm of H+ and its HCO3) when the salt brings bicarbonate."""
    b = salt * D("raw_bicarbonate") / D("softened_tds") / 61.017 / 1000
    s, c = b + K1, co2 / 44.01 / 1000
    h = (-s + math.sqrt(s * s + 4 * K1 * c)) / 2          # h (b + h) = K1 (c - h)
    return b, h, h * 1000 * (LAMBDA["H"] + LAMBDA["HCO3"])
# [end: gas]


# [start: tank]
def tank(c0, c_in, tau, t):
    """Concentration in a mixed tank, t hours after the inlet changes to c_in."""
    return c_in + (c0 - c_in) * math.exp(-t / tau)


def time_to(c0, c_in, tau, c):
    return tau * math.log((c0 - c_in) / (c - c_in))
# [end: tank]


def hourly(new, start=6 + 1 / 6, fault=5.0, dt=1 / 600):
    """The same balance with the level of the design day, step by step."""
    usable = D("permeate_tank_volume") * D("tank_usable_fraction")
    gone = D("tank_deficit_profile")                                   # at the END of each hour
    c = t = 0.0
    over = c5 = None
    while True:
        h = start + t
        i = int(h) % 24
        level = usable - (gone[i - 1] + (gone[i] - gone[i - 1]) * (h - int(h)))
        c += ((0.5 if t < fault else 0.0) - c) * new / level * dt
        t += dt
        if over is None and c >= .1:
            over = t
        if c5 is None and t >= fault:
            c5 = c
        if c5 is not None and c <= .1:
            return over, c5, t - fault


def main():
    s1 = D("first_pass_permeate_tds") / D("softened_tds")
    s2 = D("second_pass_permeate_tds") / D("first_pass_permeate_tds")
    out = [f"passage first {s1:.5f} second {s2:.5f} both {s1 * s2:.6f}; reduction {1 / s1:.1f} {1 / s2:.1f} {1 / s1 / s2:.0f}",
           "ion  softened  limit  allowed passage  after one  margin  after two"]
    for ion, c in softened().items():
        out.append(f"{ion:14s} {c:8.3f} {LIMIT[ion]:7.2f} {LIMIT[ion] / c:8.3f} {c * s1:9.4f} {LIMIT[ion] / c / s1:7.1f} {c * s1 * s2:9.5f}")
    na = softened()["sodium"]
    for bad in (0.10, 0.30, 0.50):
        out.append(f"first pass lets {bad:.2f} through: sodium {na * bad:.1f}, after second {na * bad * s2:.2f}")
    write_output(__file__, "a_passes", out)

    v, q, w2 = D("carbon_volume_total"), D("first_pass_feed_flow"), D("second_pass_feed_flow") - D("second_pass_permeate_flow")
    c0 = D("raw_free_chlorine")
    out = [f"contact at {q:.4f} m3/h: {contact(v, q):.2f} min, each {contact(v / 2, q):.2f}",
           f"if second-pass concentrate returns after it: {q - w2:.4f} -> {contact(v, q - w2):.2f} min",
           f"both trains: {contact(v, 2 * q):.2f}, each {contact(v / 2, 2 * q):.2f}; carbon needed {2 * q * 10 / 60 * 1000:.0f} L",
           f"Kabul {contact(v, D('first_pass_feed_flow_kabul')):.2f}; less concentrate {contact(v, D('first_pass_feed_flow_kabul') - w2):.2f}",
           f"k needed {math.log(c0 / .1) / contact(v, q):.4f}; k when bed 1 gives 0.1: {math.log(c0 / .1) / contact(v / 2, q):.4f}"]
    half = contact(v / 2, q)
    for k in (0.6, 0.45, math.log(5) / half, 0.2, 0.1):
        c1 = after_bed(c0, k, half)
        out.append(f"k {k:.3f}: bed 1 {c1:.4f}, bed 2 {after_bed(c1, k, half):.4f}; both trains "
                   f"{after_bed(c0, k, half / 2):.4f} {after_bed(c0, k, half):.4f}")
    for x in (0.5, 1.0, 2.0):
        out.append(f"c0 {x}: when bed 1 gives 0.1, bed 2 gives {.01 / x:.4f}")
    new = read("revised_water", "carbon_volume_total")
    out += [f"revised {new:.0f} L: {contact(new, q):.2f} min at {q:.4f}; both trains {contact(new, 2 * q):.2f}",
            f"revised, second pass off, recovery {read('revised_water', 'recovery_second_pass_off'):.2f}: "
            f"{contact(new, D('first_pass_permeate_flow') / read('revised_water', 'recovery_second_pass_off')):.2f} min"]
    write_output(__file__, "b_carbon", out)
    table("ch31-carbon.csv", ["t", "a", "b", "c"],
          [(half * i / 10, *[after_bed(c0, k, half * i / 10) for k in (0.6, math.log(5) / half, 0.1)]) for i in range(21)])

    co2 = D("raw_carbon_dioxide")
    p2, p1 = D("second_pass_permeate_tds"), D("first_pass_permeate_tds")
    h, kc = co2_conductivity(co2)
    out = ["softened water, dilute limit: ion, mg/L, mmol/L, uS/cm"]
    out += [f"  {k:12s} {c:8.2f} {m:8.3f} {x:8.1f}" for k, (c, m, x) in ion_parts().items()]
    out += [f"together {ion_conductivity(D('softened_tds')):.1f} uS/cm, {ion_conductivity(1):.4f} per mg/L (NaCl {salt_conductivity(1):.3f})",
            f"CO2 {co2:.3f} mg/L = {co2 / 44.01:.4f} mmol/L; without bicarbonate H+ {h:.4g} mol/L pH {-math.log10(h):.2f}; {kc:.3f} uS/cm"]
    def meter(c, gas=co2):
        return ion_conductivity(c) + gas_part(c, gas)[2]

    leaks = [(f"leak {x:.2f}", p2 * (1 - x) + x * p1) for x in (0.05, 0.10)]
    for name, c in [("after pass 1", p1), ("after pass 2", p2)] + leaks:
        b, g, k = gas_part(c, co2)
        out.append(f"{name}: salt {c:.3f} mg/L, ions {ion_conductivity(c):.2f}, HCO3 {b:.3g}, H+ {g:.3g} mol/L pH {-math.log10(g):.2f}, "
                   f"gas {k:.2f}, meter {meter(c):.2f} uS/cm")
    more = co2 * 10 ** .2
    out += [f"rejection of salt {1 - p2 / p1:.4f}; seen by the meters {1 - meter(p2) / meter(p1):.4f}",
            f"share of the gas after pass 2 {gas_part(p2, co2)[2] / meter(p2):.3f}; reading with 5 % leak / healthy {meter(leaks[0][1]) / meter(p2):.3f}",
            f"meter read as salt: {meter(p2) / ion_conductivity(1):.2f} mg/L",
            f"well pH 7.4 instead of 7.6: CO2 {more:.1f} mg/L, healthy meter {meter(p2, more):.2f} uS/cm"]
    write_output(__file__, "e_conductivity", wrap(out))

    out = [f"zero colonies in {x} mL: below {-math.log(.05) / x:.3g} per mL (95 %)" for x in (1, 10, 100, 1000)]
    out += [f"doublings from 1 to {x}: {math.log2(x):.2f}" for x in (50, 100, 200)]
    out += [f"doubling 6 h: 1 to 50 in {6 * math.log2(50):.1f} h, 50 to 100 in 6 h, 50 to 200 in 12 h",
            f"treatments between monthly samples {30 * D('dialysis_treatments_design_day')}, in two more days {2 * D('dialysis_treatments_design_day')}"]
    write_output(__file__, "g_samples", out)

    usable = D("permeate_tank_volume") * D("tank_usable_fraction")
    low = usable - D("tank_balancing_volume")
    q1 = D("first_pass_permeate_flow")
    new = q1 * (q - w2) / q
    tau = low / new
    full, tau = usable / new, low / new
    out = [f"usable {usable:.2f} m3, lowest level of the day {low:.3f} (end of hour 19); share of fresh water {(q - w2) / q:.4f}",
           f"fresh water {new:.4f} m3/h; tau full tank {full:.3f} h, lowest level {tau:.3f} h"]
    for name, x in (("full tank", full), ("lowest level", tau)):
        for c in (0.5, 0.4, 0.2, 0.15):
            out.append(f"{name}, inlet {c}: 0.1 mg/L after {time_to(0, c, x, .1):.2f} h; after 4 h {tank(0, c, x, 4):.3f}, 5 h {tank(0, c, x, 5):.3f}")
    peak = tank(0, .5, full, 5)
    again = time_to(peak, 0, full, .1)
    out.append(f"full tank, repaired after 5 h at {peak:.3f}: 0.1 again after {again:.2f} h more; above the limit {5 + again - time_to(0, .5, full, .1):.2f} h")
    out += [f"with the hourly level, fault at 6:10: limit after {over:.2f} h, after 5 h {c5:.3f}, 0.1 again {back:.2f} h after the repair"
            for over, c5, back in [hourly(new)]]
    s = s2
    ret = D("dialysis_loop_return_flow")
    ct = q1 * p1 / (q1 + ret * (1 - s))
    out.append(f"salt in the tank with the loop return: {ct:.2f} mg/L; dialysis water {s * ct:.3f}")
    write_output(__file__, "h_tank", wrap(out))
    table("ch31-tank.csv", ["t", "a", "b", "d"],
          [(i / 4, tank(0, .5, full, i / 4) if i <= 20 else tank(peak, 0, full, i / 4 - 5), tank(0, .15, full, i / 4),
            .5 if i <= 20 else 0) for i in range(61)])


if __name__ == "__main__":
    main()
