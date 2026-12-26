"""Numbers of the worked examples of appendix J: "121 C, 15 pounds of pressure, 15 minutes", read in three ways.

    python companion/appJ/appJ_examples.py        # -> companion/appJ/expected/a_pounds.txt
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from bookdata import read, write_output  # noqa: E402
from steam import p_sat, t_sat           # noqa: E402

PSI = 0.45359237 * 9.80665 / 0.0254**2 / 1000      # kPa; pound and inch are exact, appendix A
SEA = 101.325                                      # kPa, standard atmosphere
HERAT = read("design", "atmospheric_pressure")
KABUL = read("design", "atmospheric_pressure_kabul")


# [start: reading]
def reading(psi, atmosphere, gauge=True):
    """Absolute pressure (kPa) and saturation temperature (C) of `psi` pounds per square inch."""
    p = psi * PSI + (atmosphere if gauge else 0)
    return p, t_sat(p)


def lethal_rate(t, z=10, reference=121.1):
    return 10 ** ((t - reference) / z)
# [end: reading]


def gauge_needed(t, atmosphere):
    return p_sat(t) - atmosphere


def main():
    lines = [f"1 psi = {PSI:.4f} kPa; 15 psi = {15 * PSI:.1f} kPa", "",
             "15 pounds read as        P abs, kPa   T sat, C   L (z = 10)"]
    for name, atm, gauge in (("absolute", SEA, False), ("gauge, sea level", SEA, True),
                             ("gauge, Herat", HERAT, True), ("gauge, Kabul", KABUL, True)):
        p, t = reading(15, atm, gauge)
        lines.append(f"{name:<24}{p:10.1f}{t:11.1f}{lethal_rate(t):13.3f}")
    lines += ["", "gauge pressure for 121 C:"] + [
              f"  {n}: {gauge_needed(121, a):.1f} kPa = {gauge_needed(121, a) / PSI:.1f} psi"
              for n, a in (("Herat", HERAT), ("Kabul", KABUL))] + [
              "20 pounds, gauge, Kabul: {:.1f} kPa absolute, {:.1f} C".format(*reading(20, KABUL)),
              f"320 kPa, gauge, Herat: {320 + HERAT:.1f} kPa absolute; at sea level {320 + SEA:.1f}"]
    write_output(__file__, "a_pounds", lines)


if __name__ == "__main__":
    main()
