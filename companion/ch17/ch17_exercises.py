"""Chapter 17: numbers of the worked examples and of the exercises."""
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from bookdata import write_output                      # noqa: E402
from ch17_basis import air_flow, proof_time, temperature_factor, test_pressure, years_to_full   # noqa: E402
from ch17_site import KABUL, pressure                        # noqa: E402

MOLAR = {"Ca": (40.078, 2, 59.5), "Mg": (24.305, 2, 53.0), "Na": (22.990, 1, 50.1), "K": (39.098, 1, 73.5),
         "HCO3": (61.017, 1, 44.5), "SO4": (96.06, 2, 80.0), "Cl": (35.45, 1, 76.3), "NO3": (62.004, 1, 71.4)}
SHEET = {"Ca": 72, "Mg": 36, "Na": 92, "K": 5, "HCO3": 366, "SO4": 96, "Cl": 71, "NO3": 25}


def p_sat(t):
    """Saturation pressure in kPa from IAPWS-IF97 region 4 (t in Celsius)."""
    n = (0.11670521452767e4, -0.72421316703206e6, -0.17073846940092e2, 0.12020824702470e5, -0.32325550322333e7,
         0.14915108613530e2, -0.48232657361591e4, 0.40511340542057e6, -0.23855557567849, 0.65017534844798e3)
    k = t + 273.15
    v = k + n[8] / (k - n[9])
    a, b, c = v * v + n[0] * v + n[1], n[2] * v * v + n[3] * v + n[4], n[5] * v * v + n[6] * v + n[7]
    return 1000 * (2 * c / (-b + math.sqrt(b * b - 4 * a * c))) ** 4


def sheet(sheet_mg):
    """meq/L of every ion, sums of cations and anions, balance error in percent, ionic strength in mol/L."""
    e = {k: v / MOLAR[k][0] * MOLAR[k][1] for k, v in sheet_mg.items()}
    plus = sum(e[k] for k in ("Ca", "Mg", "Na", "K"))
    minus = sum(e.values()) - plus
    strength = sum(v / MOLAR[k][0] * MOLAR[k][1] ** 2 for k, v in sheet_mg.items()) / 2000
    return e, plus, minus, 100 * (plus - minus) / (plus + minus), strength


def silica_limit(silica, t):
    cs = 10 ** (4.52 - 731 / (t + 273.15))
    return cs, 1 - 1.1 * silica / cs


def lines():
    out = ["EXAMPLE 1: town at 2500 m"]
    p = pressure(2500)
    out.append(f"base {1 - .0065 * 2500 / 288.15:.5f}; pressure {p:.2f} kPa; gauge at 134 C {p_sat(134) - p:.1f}, at 121 C {p_sat(121) - p:.1f}")
    highest, reading = test_pressure(1.10, 8, .8, 20, .03)
    out.append(f"F_T(20) {temperature_factor(20):.4f}, F_T(8) {temperature_factor(8):.4f}; highest {highest:.4f}, reading {reading:.4f} MPa")
    out.append("EXAMPLE 2: sheet")
    e, plus, minus, error, strength = sheet(SHEET)
    out += [" ".join(f"{k} {v:.3f}" for k, v in e.items()), f"plus {plus:.3f} minus {minus:.3f} error {error:.2f} %; I {strength:.4f}"]
    k0 = sum(MOLAR[k][2] * v for k, v in e.items())
    root = math.sqrt(strength)
    y = 10 ** (-.5 * (root / (1 + root) - .3 * strength))
    out.append(f"kappa0 {k0:.0f}, y^2 {y * y:.3f}, kappa {k0 * y * y:.0f} uS/cm; hardness {50.04 * (e['Ca'] + e['Mg']):.0f}")
    out.append("silica 30 mg/L at 8 C: solubility {:.1f}, limit {:.3f}; at 20 C {:.1f}, {:.3f}".format(*silica_limit(30, 8), *silica_limit(30, 20)))
    out.append("EXAMPLE 3: margins")
    g = 1.03 ** 8
    need = 140 * g * 1.3 * 1.1
    out.append(f"growth {g:.3f}, need {need:.1f}, loads {need / 6.8:.1f}, machines {math.ceil(need / 6.8) / 13.66:.2f}; "
               f"3 machines {3 * 13.66 * 6.8:.0f} units, full after {years_to_full(3 * 13.66 * 6.8, 140 * 1.43, .03):.1f} years")
    out.append("EXERCISES")
    p = pressure(1400)
    out.append(f"2: {p:.2f} kPa; p_sat(121) {p_sat(121):.1f}; gauge {p_sat(121) - p:.1f}; sea level gauge {p_sat(121) - 101.325:.1f}")
    out.append(f"4: bicarbonate {4.5 * 61.017:.0f} mg/L")
    out.append(f"5: samples {math.log(.05) / math.log(.95):.1f}; with 12: {1 - .95 ** 12:.3f}")
    area = math.pi / 4
    out.append(f"6: {35 * area:.1f} m3/h, {35 * area * .2:.2f} m3, in 2 h {35 * area * .1:.2f} m3/h")
    out.append(f"7: Kabul 8 kW, 12 -> 22 C: {air_flow(8, KABUL, 10, 17):.0f} m3/h; sea level {air_flow(8, 0, 10, 17):.0f}")
    out.append(f"8: {proof_time(3000, .9) / 2 / 24:.0f} d; 60 d prove {1 - math.exp(-2 * 1440 / 3000):.3f}")
    a = temperature_factor(10) * .8
    out.append(f"9: factor {a:.4f}; A 44 m3/d gives {44 * a:.2f} m3/d = {44 * a / 24:.3f} m3/h, needs {20.63 / (44 * a / 24):.1f} h; B 1.2 needs {20.63 / 1.2:.1f} h")
    cs, y10 = silica_limit(26, 6)
    out.append(f"10: 6 C silica 26: {cs:.1f}, {y10:.3f}; concentrate ratio 0.65 to 0.70: {(1 / .65 - 1) / (1 / .7 - 1):.3f}")
    out.append(f"11: load heat at 26 C room {54 * 50.2 * (134 - 26) / 57600:.2f} kW; doors {54 * 207.3 * 44 / 57600:.2f} kW")
    out.append(f"12: 135 C for 3 min: {3 * 10 ** 1.39:.1f} min at 121.1 C")
    out.append(f"self: supply 8 h: inflow {52.24 / 8:.2f} m3/h, tank {52.24 * 16 / 24:.1f} m3; 4000 h, 95 %, 3 units {proof_time(4000, .95) / 3 / 24:.0f} d; "
               f"no sulphate: error {100 * 3.019 / (21.675 - 3.019) + 100 * .043 / 18.656:.1f} %")
    return out


if __name__ == "__main__":
    write_output(__file__, "ch17_exercises", [part for s in lines() for part in ([s] if len(s) <= 78 else [s[:77], "  " + s[77:154], *(["  " + s[154:]] if len(s) > 154 else [])])])
