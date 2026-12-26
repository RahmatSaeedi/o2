"""Numbers of the worked examples, self-tests, studio and exercises of chapter 45."""
import math

import ch45_model as M
import steam
from bookdata import write_output
from ch45_kabul import G, d, k, studio
from ch45_sensitivity import BANDS, FIVE, first_order, triangle_sd
from ch45_verify import chain, morning


def clapeyron(t=134.0):
    """dP/dT, volume difference and T dv dP/dT against the enthalpy difference of the table."""
    s = steam.saturated(p=steam.p_sat(t))
    slope, dv = (steam.p_sat(t + 1) - steam.p_sat(t - 1)) / 2, s.vg - steam.liquid(400.0, t).v
    return slope, dv, (t + 273.15) * dv * slope, s.hg - s.hf


def resin(soft, hardness, q=50.0):
    return soft * hardness / q


def recovery_elasticity(permeate, y, raw, hardness):
    return -permeate / y * (1 + 7 * hardness / 50000) / raw


def cold_threshold(si=28.0, y=0.60):
    """Water temperature (C) at which the silica limit falls to y."""
    return 731 / (4.52 - math.log10(1.1 * si / (1 - y))) - 273.15


def main():
    out = ["example 1  slope {:.2f} kPa/K, dv {:.4f}, product {:.0f}, table {:.0f} kJ/kg".format(*clapeyron())]
    h = 1.3 * d("raw_hardness")
    v = chain(H=h)
    out += [f"example 2  hardness {h:.1f}, raw {v['raw']:.2f}, load {v['soft'] * h / 1000:.2f} kg/d, margin {15000 / (v['soft'] * h):.2f}, "
            f"resin {resin(v['soft'], h):.0f} L"]
    v = chain(H=k("raw_hardness"), wc=k("soft_water_per_cycle"))
    out += [f"example 3  soft {v['soft']:.1f}, raw {v['raw']:.1f}, resin {resin(v['soft'], k('raw_hardness')):.0f} L"]
    g = morning()
    out += [f"self-test  half UA after 7 h: {22 + 112 * math.exp(-7 / g['tau'] / 2):.0f} C;  backwash elasticity {d('filter_backwash_design_day') / chain()['raw']:.3f}",
            f"           triangle 4, 6, 12: {triangle_sd(4, 6, 12):.2f};  silica 22 at 8 C: limit {1 - 1.1 * 22 / k('silica_solubility_winter'):.3f}",
            f"           cold threshold {cold_threshold():.1f} C;  silica for recovery 0.70 at 8 C {0.30 * k('silica_solubility_winter') / 1.1:.1f} mg/L",
            f"           hardness for 300 L in Kabul {15000 / k('softened_water_design_day') if 'softened_water_design_day' else 0:.0f} mg/L"]
    v = chain(D=6.72)
    out += [f"exercise 1  permeate {v['permeate']:.2f}, feed {v['ro']:.2f}, soft {v['soft']:.2f}, raw {v['raw']:.2f}"]
    r = g["rows"]["ordinary"]["need"]
    out += [f"exercise 2  {r:.1f} kg / {g['free'] + 40:.1f} kg/h = {r / (g['free'] + 40):.2f} h"]
    drop = d("atmospheric_pressure") - k("atmospheric_pressure")
    slope = (steam.p_sat(122) - steam.p_sat(120)) / 2
    out += [f"exercise 3  slope {slope:.2f} kPa/K, fall {drop / slope:.2f} K, ratio {10 ** (-drop / slope / 10):.2f}"]
    out += [f"exercise 4  Herat {recovery_elasticity(20.626, .70, 52.24, d('raw_hardness')):.2f}, Kabul {recovery_elasticity(20.626, .60, 58.26, k('raw_hardness')):.2f}"]
    out += [f"exercise 5  {0.5 * 0.1 ** 2:.3f}, {0.005 ** 5:.1e}"]
    s, u, _, _ = first_order()
    t = dict(zip(FIVE, (a * b for a, b in zip(s, u))))
    pair = t.pop("elective_cases_per_room") + t.pop("units_per_case")
    ur = math.sqrt(pair ** 2 + sum(x * x for x in t.values()))
    out += [f"exercise 6  {ur:.3f}, {ur * d('units_design_day'):.0f} units;  all together {pair + sum(t.values()):.3f}"]
    one = [M.run(**a, fixed=M.run())["raw_water_design_day"] - d("raw_water_design_day") for a in (
        dict(change={"raw_water_temperature_winter": 8.0, "raw_water_temperature_summer": 22.0}),
        dict(change={"raw_silica": 28.0}), dict(water="kabul"))]
    out += [f"exercise 7  sum of single changes {sum(one):.2f}, all {k('raw_water_design_day') - d('raw_water_design_day'):.2f}, product "
            f"{4.33 * 7 * (k('raw_hardness') - d('raw_hardness')) / 50000:.2f}"]
    out += [f"exercise 8  {d('units_design_day_high') / (d('cycles_per_sterilizer_day') * d('units_per_cycle')):.1f} machines"]
    out += [f"exercise 10  contact {340 / 1000 / d('first_pass_feed_flow') * 60:.1f} min, regenerations {d('softener_regenerations_design_day') * 0.6:.2f} 1/d"]
    w = studio()
    out += [f"studio  head margin {113.1 / w['head']:.2f}, impellers {19 * w['head'] / 113.1:.1f}, shaft {1.9 / 3.6 * (w['pressure'] - .2) / .52:.2f} kW, "
            f"allowed {2.2 * w['motor']:.2f} kW",
            f"        vacuum pump {w['vacuum']:.1f} m3/h, margin {80 / w['vacuum']:.2f};  door margin {235.6 / w['door']:.2f};  suction lost {(d('atmospheric_pressure') - w['p']) * 1000 / 965.3 / G + 0.0:.2f} m",
            f"        silica limits {0.25 * w['solubility'] / 1.1:.1f} and {0.30 * w['solubility'] / 1.1:.1f} mg/L"]
    assert len(BANDS) == 15
    write_output(__file__, "d_answers", M.fold(out))


if __name__ == "__main__":
    main()
